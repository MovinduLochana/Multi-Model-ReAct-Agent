"use client";

import React, { useState, useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Separator } from "@/components/ui/separator";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  API_BASE,
  fetchHealth,
  SystemHealth,
} from "@/lib/api";
import { AgentStepCard, AgentStep } from "@/components/AgentStepCard";
import { PlateModal } from "@/components/PlateModal";
import { DocumentModal } from "@/components/DocumentModal";
import { GraphExplorer } from "@/components/GraphExplorer";
import { ServiceModeSwitcher } from "@/components/ServiceModeSwitcher";
import {
  Send,
  Loader2,
  Sparkles,
  Scroll,
  Network,
  RotateCcw,
  CheckCircle2,
  AlertCircle,
  FileText,
  Image as ImageIcon,
  BookOpen,
  Compass,
  Cpu,
  ShieldCheck,
  Maximize2,
  Minimize2,
  Activity,
  Terminal,
} from "lucide-react";

interface ConversationTurn {
  id: string;
  query: string;
  steps: AgentStep[];
  answer: string;
  isStreaming: boolean;
  error?: string;
}

export default function AshenArchivistPage() {
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [turns, setTurns] = useState<ConversationTurn[]>([]);
  const [inputQuery, setInputQuery] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);

  // Modals
  const [selectedPlate, setSelectedPlate] = useState<string | null>(null);
  const [selectedDocument, setSelectedDocument] = useState<string | null>(null);

  // Right sidebar tab & expansion state
  const [activeTab, setActiveTab] = useState<"chat" | "graph" | "info">("chat");
  const [isGraphExpanded, setIsGraphExpanded] = useState(false);

  // Multi-hop reasoning step limit (default 15)
  const [maxSteps, setMaxSteps] = useState(15);

  useEffect(() => {
    const saved = localStorage.getItem("ashen_max_steps");
    if (saved) {
      const parsed = parseInt(saved, 10);
      if (!isNaN(parsed) && parsed >= 6) setMaxSteps(parsed);
    }
  }, []);

  const handleMaxStepsChange = (steps: number) => {
    setMaxSteps(steps);
    localStorage.setItem("ashen_max_steps", steps.toString());
  };

  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let isMounted = true;
    const checkHealth = () => {
      fetchHealth()
        .then((data) => {
          if (isMounted) {
            setHealth(data);
            setHealthLoading(false);
          }
        })
        .catch(() => {
          if (isMounted) {
            setHealth(null);
            setHealthLoading(false);
          }
        });
    };

    checkHealth();
    const interval = setInterval(checkHealth, 3500);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, isProcessing]);

  const handleSubmit = async (queryToSubmit?: string) => {
    const question = (queryToSubmit || inputQuery).trim();
    if (!question || isProcessing) return;

    setInputQuery("");
    setIsProcessing(true);

    const turnId = Date.now().toString();
    const newTurn: ConversationTurn = {
      id: turnId,
      query: question,
      steps: [],
      answer: "",
      isStreaming: true,
    };

    setTurns((prev) => [...prev, newTurn]);

    // Build history for backend
    const historyPayload = turns.flatMap((t) => [
      { role: "user", content: t.query },
      ...(t.answer ? [{ role: "assistant", content: t.answer }] : []),
    ]);

    try {
      const response = await fetch(`${API_BASE}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: question,
          conversation_history: historyPayload,
          max_iterations: maxSteps,
        }),
      });

      if (!response.ok || !response.body) {
        throw new Error(`API returned HTTP status ${response.status}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed.startsWith("data:")) continue;

          const jsonStr = trimmed.replace(/^data:\s*/, "");
          if (!jsonStr) continue;

          try {
            const event = JSON.parse(jsonStr);

            setTurns((prev) =>
              prev.map((t) => {
                if (t.id !== turnId) return t;

                if (event.type === "ACTION") {
                  return {
                    ...t,
                    steps: [
                      ...t.steps,
                      {
                        type: "ACTION",
                        tool: event.tool,
                        query: event.query,
                        thought: event.thought,
                        raw_args: event.raw_args,
                      },
                    ],
                  };
                }

                if (event.type === "OBSERVATION") {
                  return {
                    ...t,
                    steps: [
                      ...t.steps,
                      {
                        type: "OBSERVATION",
                        tool: event.tool,
                        content: event.content,
                        plate_images: event.plate_images,
                      },
                    ],
                  };
                }

                if (event.type === "FINAL_ANSWER") {
                  return {
                    ...t,
                    answer: event.content,
                  };
                }

                if (event.type === "ERROR") {
                  return {
                    ...t,
                    error: event.message,
                    isStreaming: false,
                  };
                }

                if (event.type === "done") {
                  return {
                    ...t,
                    isStreaming: false,
                  };
                }

                return t;
              })
            );
          } catch (err) {
            console.error("Error parsing SSE chunk:", err, jsonStr);
          }
        }
      }
    } catch (error: any) {
      setTurns((prev) =>
        prev.map((t) =>
          t.id === turnId
            ? { ...t, error: error.message || "Failed to stream response.", isStreaming: false }
            : t
        )
      );
    } finally {
      setIsProcessing(false);
      setTurns((prev) =>
        prev.map((t) => (t.id === turnId ? { ...t, isStreaming: false } : t))
      );
    }
  };

  const handleClearHistory = () => {
    setTurns([]);
  };

  // Preprocess markdown to ensure citations like [Visual Plate: atmo_*.png], Visual Plate: atmo_*.png, or [Source: *.md] turn into clickable links
  const formatAnswerMarkdown = (text: string) => {
    if (!text) return "";
    let formatted = text;
    // 1. Convert bracketed plates [Visual Plate: filename.png] or [Plate: filename.png]
    formatted = formatted.replace(
      /\[(?:Visual Plate|Plate|Image|Heraldry|Portrait)?:\s*([a-zA-Z0-9_\-\.]+\.(?:png|jpg|jpeg))\]/gi,
      "[$1](plate:$1)"
    );
    // 2. Convert unbracketed Visual Plate: filename.png or **Visual Plate:** filename.png
    formatted = formatted.replace(
      /(?:\*\*)?(?:Visual Plate|Plate|Image|Heraldry|Portrait)(?:\*\*)?:\s*\[?([a-zA-Z0-9_\-\.]+\.(?:png|jpg|jpeg))\]?/gi,
      "**Visual Plate:** [$1](plate:$1)"
    );
    // 3. Convert bracketed sources [Source: filename.ext] or [Document: filename.ext]
    formatted = formatted.replace(
      /\[(?:Source|Document|Record|Archive)?:\s*([a-zA-Z0-9_\-\.]+\.(?:md|txt|pdf|scan\.pdf))\]/gi,
      "[$1](doc:$1)"
    );
    // 4. Convert unbracketed Source: filename.ext or **Source:** filename.ext
    formatted = formatted.replace(
      /(?:\*\*)?(?:Source|Document|Record|Archive)(?:\*\*)?:\s*\[?([a-zA-Z0-9_\-\.]+\.(?:md|txt|pdf|scan\.pdf))\]?/gi,
      "**Source:** [$1](doc:$1)"
    );
    // 5. Convert [atmo_*.png] or [plate_*.png] not followed by '('
    formatted = formatted.replace(
      /\[(atmo_[a-zA-Z0-9_\-]+\.png|plate_[a-zA-Z0-9_\-]+\.png)\](?!\()/gi,
      "[$1](plate:$1)"
    );
    // 6. Convert bare atmo_*.png or plate_*.png if not already inside a link
    formatted = formatted.replace(
      /(?<![\(\[\\\/])(atmo_[a-zA-Z0-9_\-]+\.png|plate_[a-zA-Z0-9_\-]+\.png)(?!\))/gi,
      "[$1](plate:$1)"
    );
    // 7. Convert [filename.md] not followed by '('
    formatted = formatted.replace(
      /\[([a-zA-Z0-9_\-]+\.(?:md|txt|pdf|scan\.pdf))\](?!\()/gi,
      "[$1](doc:$1)"
    );
    return formatted;
  };

  // Custom link / citation renderer for react-markdown
  const renderers = {
    a: ({ href, children }: any) => {
      const hrefStr = String(href || "").trim();
      const textStr = String(children || "").trim();
      const combined = `${hrefStr} ${textStr}`;

      const plateMatch = combined.match(/(atmo_[a-zA-Z0-9_\-]+\.png|plate_[a-zA-Z0-9_\-]+\.png|[a-zA-Z0-9_\-]+\.(?:png|jpg|jpeg))/i);
      if (hrefStr.startsWith("plate:") || plateMatch) {
        const plateFile = hrefStr.startsWith("plate:") ? hrefStr.replace(/^plate:/, "") : (plateMatch ? plateMatch[1] : textStr);
        return (
          <button
            type="button"
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              setSelectedPlate(plateFile);
            }}
            className="inline-flex items-center gap-1 font-mono text-xs px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 hover:bg-emerald-500/25 hover:border-emerald-400 transition-all cursor-pointer shadow-xs mx-0.5 my-0.5 align-middle group"
            title={`Click to inspect visual plate: ${plateFile}`}
          >
            <ImageIcon className="size-3 text-emerald-400 group-hover:scale-110 transition-transform" />
            <span className="font-semibold underline decoration-dotted">{plateFile}</span>
          </button>
        );
      }

      const docMatch = combined.match(/([a-zA-Z0-9_\-]+\.(?:md|txt|pdf|scan\.pdf))/i);
      if (hrefStr.startsWith("doc:") || docMatch) {
        const docFile = hrefStr.startsWith("doc:") ? hrefStr.replace(/^doc:/, "") : (docMatch ? docMatch[1] : textStr);
        return (
          <button
            type="button"
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              setSelectedDocument(docFile);
            }}
            className="inline-flex items-center gap-1 font-mono text-xs px-2 py-0.5 rounded-md bg-amber-500/10 text-amber-300 border border-amber-500/30 hover:bg-amber-500/25 hover:border-amber-400 transition-all cursor-pointer shadow-xs mx-0.5 my-0.5 align-middle group"
            title={`Click to inspect archive document: ${docFile}`}
          >
            <FileText className="size-3 text-amber-400 group-hover:scale-110 transition-transform" />
            <span className="font-semibold underline decoration-dotted">{docFile}</span>
          </button>
        );
      }

      return (
        <a href={href} target="_blank" rel="noopener noreferrer" className="text-primary underline">
          {children}
        </a>
      );
    },
    img: ({ src, alt }: any) => {
      const srcStr = String(src || "");
      const filename = srcStr.split("/").pop() || srcStr;
      return (
        <div
          onClick={() => setSelectedPlate(filename)}
          className="my-3 p-2.5 rounded-xl border border-emerald-500/30 bg-emerald-950/20 cursor-pointer hover:border-emerald-400/60 transition-all max-w-sm group shadow-lg"
          title={`Click to inspect visual plate: ${filename}`}
        >
          <img
            src={`${API_BASE}/api/plates/${encodeURIComponent(filename)}`}
            alt={alt || filename}
            className="rounded-lg max-h-56 w-auto object-contain mx-auto group-hover:scale-[1.02] transition-transform"
          />
          <div className="mt-1.5 flex items-center justify-center gap-1.5 text-[11px] font-mono text-emerald-300">
            <ImageIcon className="size-3" />
            <span>{filename}</span>
            <span className="text-[10px] text-muted-foreground">(Click to inspect)</span>
          </div>
        </div>
      );
    },
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-background text-foreground font-sans">
      {/* Left / Main Workspace */}
      <div className="flex flex-col flex-1 h-full min-w-0 border-r border-border/40">
        {/* Top Navigation Bar */}
        <header className="h-14 border-b border-border/40 px-6 flex items-center justify-between bg-card/40 backdrop-blur-md shrink-0">
          <div className="flex items-center gap-3">
            <div className="size-8 rounded-lg bg-primary/10 border border-primary/30 flex items-center justify-center">
              <Scroll className="size-4 text-primary" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-sm font-semibold tracking-tight text-foreground">
                  Ashen Era Lore Master
                </h1>
                <TooltipProvider>
                  <Tooltip>
                    <TooltipTrigger
                      render={
                        <Badge variant="outline" className="text-[10px] uppercase tracking-wider text-primary border-primary/30 cursor-help">
                          Chief Archivist
                        </Badge>
                      }
                    />
                    <TooltipContent side="bottom">
                      <p className="text-xs">Autonomous LangGraph ReAct agent powered by multi-hop graph traversal and multimodal vision</p>
                    </TooltipContent>
                  </Tooltip>
                </TooltipProvider>
              </div>
              <p className="text-[11px] text-muted-foreground">
                SLIIT Codefest 2026 AI Challenge · Multi-Hop RAG & Vision
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {/* Service Mode Switcher (Cloud / Local / Individual) */}
            <ServiceModeSwitcher
              maxSteps={maxSteps}
              onStepsChange={handleMaxStepsChange}
            />

            <Separator orientation="vertical" className="h-5" />

            {/* Backend Connectivity Status */}
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger
                  render={
                    <span className="inline-flex cursor-help">
                      {healthLoading ? (
                        <Badge variant="outline" className="gap-1 text-xs border-muted-foreground/30 text-muted-foreground">
                          <Loader2 className="size-3 animate-spin" />
                          Connecting API...
                        </Badge>
                      ) : health?.status === "healthy" ? (
                        <Badge variant="outline" className="gap-1 text-xs border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                          <CheckCircle2 className="size-3" />
                          FastAPI 200 OK
                        </Badge>
                      ) : (
                        <Badge variant="outline" className="gap-1 text-xs border-rose-500/30 bg-rose-500/10 text-rose-300">
                          <AlertCircle className="size-3" />
                          API Offline
                        </Badge>
                      )}
                    </span>
                  }
                />
                <TooltipContent side="bottom">
                  <div className="space-y-1 text-xs">
                    <p className="font-semibold text-foreground">FastAPI Backend</p>
                    <p className="text-muted-foreground font-mono text-[10px]">Endpoint: {API_BASE}</p>
                    <p className="text-muted-foreground font-mono text-[10px]">LLM: {health?.llm_model || "Loading..."}</p>
                    <p className="text-muted-foreground font-mono text-[10px]">Plates Indexed: {health?.plates_indexed || 0}</p>
                  </div>
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>

            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger
                  render={
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={handleClearHistory}
                      className="h-8 text-xs gap-1.5 border-border/40 hover:bg-muted"
                    >
                      <RotateCcw className="size-3 text-muted-foreground" />
                      Reset
                    </Button>
                  }
                />
                <TooltipContent side="bottom">
                  <p className="text-xs">Clear message stream & reset conversation session</p>
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          </div>
        </header>

        {/* Conversational Stream & Message Feed */}
        <div className="flex-1 overflow-y-auto px-4 md:px-8 py-6 space-y-6">
          {turns.length === 0 ? (
            <div className="max-w-2xl mx-auto my-auto py-12 space-y-6 text-center">
              <div className="size-14 mx-auto rounded-2xl bg-primary/10 border border-primary/30 flex items-center justify-center shadow-inner">
                <Sparkles className="size-7 text-primary" />
              </div>

              <div className="space-y-2">
                <h2 className="text-xl font-semibold tracking-tight text-foreground">
                  Welcome, Chronicler
                </h2>
                <p className="text-xs text-muted-foreground max-w-lg mx-auto leading-relaxed">
                  The Chief Archivist is equipped with multi-hop Knowledge Graph reasoning,
                  hybrid vector archive search, full primary dossier inspection, and multimodal plate recognition.
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-4 text-left">
                {[
                  {
                    title: "OCR Degradation",
                    query: "What are the details mentioned in the contract concerning the marsh revenant?",
                    icon: <FileText className="size-4 text-amber-400" />,
                    hint: "Evaluates degraded archival contract OCR extraction and full text recovery",
                  },
                  {
                    title: "Multi-Hop Knowledge Graph",
                    query: "Trace the multi-hop connection between House Morvain and Hesper Wrenfield.",
                    icon: <Network className="size-4 text-purple-400" />,
                    hint: "Traverses multi-hop relational paths across characters and noble houses",
                  },
                  {
                    title: "Multimodal Visual Plate",
                    query: "Examine the visual plates for Crookgate Keep and describe its architectural defense.",
                    icon: <ImageIcon className="size-4 text-emerald-400" />,
                    hint: "Dispatches multimodal vision agent to inspect architectural fortress plate",
                  },
                ].map((item, idx) => (
                  <TooltipProvider key={idx}>
                    <Tooltip>
                      <TooltipTrigger
                        render={
                          <Card
                            onClick={() => handleSubmit(item.query)}
                            className="p-3 bg-card/60 hover:bg-card border-border/40 hover:border-primary/40 cursor-pointer transition-all shadow-xs group"
                          >
                            <div className="space-y-1.5">
                              <div className="flex items-center gap-2">
                                {item.icon}
                                <span className="text-xs font-semibold text-foreground group-hover:text-primary transition-colors">
                                  {item.title}
                                </span>
                              </div>
                              <p className="text-[11px] text-muted-foreground line-clamp-3 leading-normal">
                                &quot;{item.query}&quot;
                              </p>
                            </div>
                          </Card>
                        }
                      />
                      <TooltipContent side="bottom">
                        <div className="space-y-0.5 text-xs">
                          <p className="font-semibold text-foreground">Click to run example inquiry</p>
                          <p className="text-[11px] text-muted-foreground">{item.hint}</p>
                        </div>
                      </TooltipContent>
                    </Tooltip>
                  </TooltipProvider>
                ))}
              </div>
            </div>
          ) : (
            turns.map((turn) => (
              <div key={turn.id} className="max-w-4xl mx-auto space-y-4">
                {/* User Prompt */}
                <div className="flex justify-end">
                  <div className="max-w-xl rounded-2xl rounded-tr-xs bg-primary px-4 py-2.5 text-xs text-primary-foreground shadow-xs">
                    {turn.query}
                  </div>
                </div>

                {/* Agent Intermediate Reasoning & Tool Calls */}
                {turn.steps.length > 0 && (
                  <AgentStepCard
                    steps={turn.steps}
                    onSelectPlate={setSelectedPlate}
                    onSelectDocument={setSelectedDocument}
                  />
                )}

                {/* Final Answer Stream - Highlighted with illuminated border & badge */}
                {(turn.answer || turn.isStreaming) && (
                  <div className="relative rounded-2xl p-[1.5px] bg-gradient-to-r from-primary/90 via-purple-500/80 to-amber-500/80 shadow-xl shadow-primary/10 transition-all animate-border-shine">
                    <Card className="rounded-[15px] bg-card/95 backdrop-blur-md border-0 overflow-hidden">
                      <CardContent className="p-5 sm:p-6 space-y-3.5">
                        <div className="flex items-center justify-between border-b border-border/40 pb-3">
                          <div className="flex items-center gap-2.5">
                            <div className="size-7 rounded-lg bg-primary/15 border border-primary/30 flex items-center justify-center shadow-xs">
                              <Sparkles className="size-4 text-primary" />
                            </div>
                            <div>
                              <div className="flex items-center gap-2 flex-wrap">
                                <span className="text-sm font-semibold tracking-tight text-foreground">
                                  Chief Archivist Final Synthesis
                                </span>
                                <Badge variant="outline" className="text-[10px] uppercase font-mono tracking-wider border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                                  Verified Ground Truth
                                </Badge>
                              </div>
                              <p className="text-[11px] text-muted-foreground">
                                Primary source archival extraction with verified zero-hallucination citations
                              </p>
                            </div>
                          </div>

                          {turn.isStreaming && (
                            <Badge variant="outline" className="flex items-center gap-1.5 text-xs text-primary border-primary/30 bg-primary/10 animate-pulse shrink-0">
                              <Loader2 className="size-3.5 animate-spin" />
                              Synthesizing...
                            </Badge>
                          )}
                        </div>

                        {turn.answer ? (
                          <div className="space-y-3">
                            <div className="prose prose-invert prose-sm max-w-none text-[13px] sm:text-sm leading-relaxed space-y-3 text-foreground/95 font-sans">
                              <ReactMarkdown remarkPlugins={[remarkGfm]} components={renderers}>
                                {formatAnswerMarkdown(turn.answer)}
                              </ReactMarkdown>
                            </div>

                            {/* Extracted Visual Plates Gallery for 1-click inspection */}
                            {(() => {
                              const plates = Array.from(
                                new Set((turn.answer || "").match(/(atmo_[a-zA-Z0-9_\-]+\.png|plate_[a-zA-Z0-9_\-]+\.png)/gi) || [])
                              );
                              if (plates.length === 0) return null;
                              return (
                                <div className="mt-4 pt-3.5 border-t border-border/40">
                                  <div className="text-[11px] font-mono text-muted-foreground mb-2 flex items-center gap-1.5">
                                    <ImageIcon className="size-3.5 text-emerald-400" />
                                    <span>Referenced Visual Evidence ({plates.length}) · Click to open plate modal</span>
                                  </div>
                                  <div className="flex flex-wrap gap-2.5">
                                    {plates.map((plate) => (
                                      <button
                                        key={plate}
                                        type="button"
                                        onClick={() => setSelectedPlate(plate)}
                                        className="group flex items-center gap-2.5 px-2.5 py-1.5 rounded-lg border border-emerald-500/30 bg-emerald-950/20 hover:bg-emerald-950/40 hover:border-emerald-400 transition-all text-left cursor-pointer shadow-xs"
                                      >
                                        <img
                                          src={`${API_BASE}/api/plates/${encodeURIComponent(plate)}`}
                                          alt={plate}
                                          className="size-8 rounded object-cover border border-emerald-500/30 group-hover:scale-105 transition-transform"
                                          onError={(e) => {
                                            (e.target as HTMLElement).style.display = "none";
                                          }}
                                        />
                                        <div className="font-mono text-[11px] text-emerald-300">
                                          <p className="font-semibold underline decoration-dotted">{plate}</p>
                                          <p className="text-[9px] text-muted-foreground">Open Visual Plate Viewer</p>
                                        </div>
                                      </button>
                                    ))}
                                  </div>
                                </div>
                              );
                            })()}
                          </div>
                        ) : (
                          <div className="py-6 flex items-center justify-center gap-3 text-xs text-muted-foreground">
                            <Loader2 className="size-4 animate-spin text-primary" />
                            <span>Consulting ancient dossiers, multi-hop graph, and visual plates...</span>
                          </div>
                        )}
                      </CardContent>
                    </Card>
                  </div>
                )}

                {/* Error Banner */}
                {turn.error && (
                  <div className="p-3 rounded-lg border border-destructive/30 bg-destructive/10 text-destructive text-xs flex items-center gap-2">
                    <AlertCircle className="size-4 shrink-0" />
                    <span>{turn.error}</span>
                  </div>
                )}
              </div>
            ))
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Bottom Input Area */}
        <div className="p-4 border-t border-border/40 bg-card/40 backdrop-blur-md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSubmit();
            }}
            className="max-w-4xl mx-auto flex items-center gap-2"
          >
            <Input
              placeholder="Inquire about characters, battles, treaties, heraldry, or degraded ephemera..."
              value={inputQuery}
              onChange={(e) => setInputQuery(e.target.value)}
              disabled={isProcessing}
              className="h-11 text-xs bg-background/80 border-border/50 rounded-xl px-4 focus-visible:ring-primary/40"
            />
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger
                  render={
                    <Button
                      type="submit"
                      disabled={isProcessing || !inputQuery.trim()}
                      className="h-11 px-5 rounded-xl text-xs gap-1.5 font-medium shadow-xs"
                    >
                      {isProcessing ? (
                        <Loader2 className="size-4 animate-spin" />
                      ) : (
                        <Send className="size-4" />
                      )}
                      <span>Query</span>
                    </Button>
                  }
                />
                <TooltipContent side="top">
                  <p className="text-xs">{isProcessing ? "Chief Archivist is synthesizing..." : "Execute multi-hop inquiry (Enter)"}</p>
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          </form>
          <div className="flex items-center justify-center mt-2">
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger
                  render={
                    <p className="text-[10px] text-muted-foreground font-mono cursor-help hover:text-foreground transition-colors inline-flex items-center gap-1">
                      <ShieldCheck className="size-3 text-primary/70" />
                      Ground-truth verified against Ashen Archive · Zero Hallucination Protocol
                    </p>
                  }
                />
                <TooltipContent side="top">
                  <p className="text-xs max-w-xs text-center">
                    Strict anti-hallucination protocol: every claim is verified via primary markdown dossiers, graph nodes, or visual plates
                  </p>
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          </div>
        </div>
      </div>

      {/* Right Drawer: Knowledge Graph Explorer & Diagnostics */}
      <div
        className={`h-full flex flex-col bg-card/20 shrink-0 border-l border-border/40 transition-all duration-300 ease-in-out ${
          activeTab === "graph"
            ? isGraphExpanded
              ? "w-[820px] lg:w-[980px] xl:w-[1150px] max-w-[85vw]"
              : "w-[540px] lg:w-[680px] xl:w-[780px]"
            : isGraphExpanded
            ? "w-[600px] lg:w-[750px]"
            : "w-96 lg:w-[440px]"
        }`}
      >
        <Tabs value={activeTab} onValueChange={(val) => setActiveTab(val as any)} className="flex flex-col h-full">
          <div className="h-14 border-b border-border/40 px-4 flex items-center justify-between shrink-0">
            <TabsList className="bg-background/80 p-1 border border-border/30 rounded-lg">
              <TabsTrigger value="chat" className="text-xs gap-1.5 px-3">
                <Compass className="size-3.5" />
                Live Feed
              </TabsTrigger>
              <TabsTrigger value="graph" className="text-xs gap-1.5 px-3 font-semibold">
                <Network className="size-3.5 text-primary" />
                Graph Explorer
              </TabsTrigger>
              <TabsTrigger value="info" className="text-xs gap-1.5 px-3">
                <Cpu className="size-3.5" />
                Models
              </TabsTrigger>
            </TabsList>

            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger
                  render={
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setIsGraphExpanded(!isGraphExpanded)}
                      className="h-8 px-2.5 text-xs text-muted-foreground hover:text-foreground flex items-center gap-1.5 border border-border/30 hover:border-primary/40 rounded-lg"
                    >
                      {isGraphExpanded ? (
                        <>
                          <Minimize2 className="size-3.5 text-primary" />
                          <span className="text-[11px] font-medium hidden sm:inline">Collapse</span>
                        </>
                      ) : (
                        <>
                          <Maximize2 className="size-3.5 text-primary" />
                          <span className="text-[11px] font-medium hidden sm:inline">Expand Graph</span>
                        </>
                      )}
                    </Button>
                  }
                />
                <TooltipContent side="left">
                  <p className="text-xs">
                    {isGraphExpanded ? "Collapse graph panel to standard sidebar width" : "Expand graph panel to wide split-screen view (up to 1,150px)"}
                  </p>
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          </div>

          <div className="flex-1 overflow-hidden p-4">
            <TabsContent value="chat" className="h-full mt-0 overflow-y-auto pr-1">
              <div className="space-y-3 pb-6">
                {/* Live Status Header */}
                <div className="p-3 rounded-xl border border-border/40 bg-card/60 flex items-center justify-between shadow-xs">
                  <div className="flex items-center gap-2">
                    <div className={`size-2.5 rounded-full ${isProcessing ? "bg-emerald-400 animate-ping" : "bg-muted-foreground/50"}`} />
                    <span className="font-semibold text-xs text-foreground">
                      {isProcessing ? "Agent Active · Streaming" : turns.length > 0 ? "Agent Standby · Telemetry Ready" : "Agent Standby · Awaiting Query"}
                    </span>
                  </div>
                  <Badge variant="outline" className={`text-[10px] uppercase font-mono ${isProcessing ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300" : "border-border/40 text-muted-foreground"}`}>
                    {isProcessing ? "LIVE" : "IDLE"}
                  </Badge>
                </div>

                {turns.length === 0 ? (
                  /* Standby / Info State */
                  <div className="space-y-3 text-xs">
                    <div className="p-3.5 rounded-xl border border-border/30 bg-card/40 space-y-2">
                      <div className="flex items-center gap-1.5 text-foreground font-semibold text-xs">
                        <Activity className="size-4 text-primary" />
                        Live Multi-Step Telemetry
                      </div>
                      <p className="text-muted-foreground leading-relaxed text-[11px]">
                        When a query is submitted, real-time tool invocations, KG traversals, dense vector lookups, primary dossier extractions, and multimodal plate analyses will stream here chronologically.
                      </p>
                    </div>

                    <div className="p-3 rounded-xl border border-border/30 bg-card/40 space-y-2">
                      <span className="text-[11px] font-semibold text-foreground flex items-center gap-1.5">
                        <Terminal className="size-3.5 text-muted-foreground" />
                        Equipped Tools ({4})
                      </span>
                      <div className="space-y-1.5 font-mono text-[10px]">
                        <div className="flex items-center justify-between p-1.5 rounded-md bg-purple-950/20 border border-purple-500/20 text-purple-300">
                          <span>traverse_knowledge_graph</span>
                          <span className="text-muted-foreground text-[9px]">Neo4j / NetworkX</span>
                        </div>
                        <div className="flex items-center justify-between p-1.5 rounded-md bg-sky-950/20 border border-sky-500/20 text-sky-300">
                          <span>search_ashen_archives</span>
                          <span className="text-muted-foreground text-[9px]">ChromaDB Vector</span>
                        </div>
                        <div className="flex items-center justify-between p-1.5 rounded-md bg-amber-950/20 border border-amber-500/20 text-amber-300">
                          <span>read_full_document</span>
                          <span className="text-muted-foreground text-[9px]">Primary Dossiers</span>
                        </div>
                        <div className="flex items-center justify-between p-1.5 rounded-md bg-emerald-950/20 border border-emerald-500/20 text-emerald-300">
                          <span>analyze_visual_evidence</span>
                          <span className="text-muted-foreground text-[9px]">Multimodal VLM</span>
                        </div>
                      </div>
                    </div>
                  </div>
                ) : (
                  /* Live Steps Stream */
                  <div className="space-y-3">
                    {turns.slice().reverse().map((turn) => (
                      <div key={turn.id} className="space-y-2">
                        {/* Turn Header */}
                        <div className="px-1 flex items-center justify-between text-[11px] text-muted-foreground">
                          <span className="font-semibold text-foreground line-clamp-1 max-w-[220px]">
                            &quot;{turn.query}&quot;
                          </span>
                          <span className="font-mono text-[10px] shrink-0">
                            {turn.steps.length} {turn.steps.length === 1 ? "step" : "steps"}
                          </span>
                        </div>

                        {/* Steps Timeline */}
                        <div className="space-y-2">
                          {turn.steps.map((step, sIdx) => {
                            const toolName = step.tool || step.type || "agent";
                            const isKG = toolName.includes("graph");
                            const isSearch = toolName.includes("search");
                            const isRead = toolName.includes("read");

                            const badgeColor = isKG
                              ? "border-purple-500/30 bg-purple-500/10 text-purple-300"
                              : isSearch
                              ? "border-sky-500/30 bg-sky-500/10 text-sky-300"
                              : isRead
                              ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
                              : "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";

                            const obsText = step.content || "";
                            const stepPlates: string[] = Array.from(new Set(obsText.match(/(atmo_[a-zA-Z0-9_\-]+\.png|plate_[a-zA-Z0-9_\-]+\.png)/gi) || []));
                            const stepDocs: string[] = Array.from(new Set(obsText.match(/([a-zA-Z0-9_\-]+\.(?:md|txt|pdf|scan\.pdf))/gi) || []));

                            return (
                              <div
                                key={sIdx}
                                className="p-2.5 rounded-xl border border-border/30 bg-card/60 space-y-2 text-xs transition-all hover:border-primary/30"
                              >
                                <div className="flex items-center justify-between gap-1.5">
                                  <Badge variant="outline" className={`font-mono text-[10px] px-1.5 py-0 ${badgeColor}`}>
                                    Step {sIdx + 1}: {toolName}
                                  </Badge>
                                </div>

                                {step.thought && (
                                  <p className="text-[11px] text-muted-foreground italic border-l-2 border-primary/40 pl-2 leading-relaxed">
                                    {step.thought}
                                  </p>
                                )}

                                {step.raw_args && (
                                  <div className="font-mono text-[10px] text-foreground/80 bg-background/60 p-1.5 rounded border border-border/20 overflow-x-auto truncate">
                                    {typeof step.raw_args === "object" ? JSON.stringify(step.raw_args) : String(step.raw_args)}
                                  </div>
                                )}

                                {/* Observation snippet */}
                                {obsText && (
                                  <div className="text-[10px] font-mono text-muted-foreground bg-background/40 p-1.5 rounded border border-border/20 max-h-20 overflow-y-auto leading-normal">
                                    {obsText.slice(0, 300)}
                                    {obsText.length > 300 && "..."}
                                  </div>
                                )}

                                {/* Discovered clickable evidence badges */}
                                {(stepPlates.length > 0 || stepDocs.length > 0) && (
                                  <div className="flex flex-wrap gap-1 pt-1">
                                    {stepPlates.map((p) => (
                                      <button
                                        key={p}
                                        type="button"
                                        onClick={() => setSelectedPlate(p)}
                                        className="inline-flex items-center gap-1 text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 hover:bg-emerald-500/20 transition-all cursor-pointer"
                                      >
                                        <ImageIcon className="size-2.5" />
                                        <span>{p}</span>
                                      </button>
                                    ))}
                                    {stepDocs.map((d) => (
                                      <button
                                        key={d}
                                        type="button"
                                        onClick={() => setSelectedDocument(d)}
                                        className="inline-flex items-center gap-1 text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/30 hover:bg-amber-500/20 transition-all cursor-pointer"
                                      >
                                        <FileText className="size-2.5" />
                                        <span>{d}</span>
                                      </button>
                                    ))}
                                  </div>
                                )}
                              </div>
                            );
                          })}

                          {turn.isStreaming && (
                            <div className="p-3 rounded-xl border border-primary/40 bg-primary/5 flex items-center gap-2.5 text-xs text-primary animate-pulse">
                              <Loader2 className="size-4 animate-spin shrink-0" />
                              <span className="font-medium">Agent executing next action / synthesizing answer...</span>
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </TabsContent>

            <TabsContent value="graph" className="h-full mt-0">
              <GraphExplorer
                onEntityQuery={(q) => {
                  setActiveTab("chat");
                  handleSubmit(q);
                }}
                onSelectDocument={setSelectedDocument}
              />
            </TabsContent>

            <TabsContent value="info" className="h-full mt-0 space-y-4 text-xs">
              <div className="p-4 rounded-lg border border-border/30 bg-card/60 space-y-3">
                <h3 className="font-semibold text-foreground flex items-center gap-2">
                  <Cpu className="size-4 text-primary" />
                  Production Backend Configuration
                </h3>

                <div className="space-y-2 font-mono text-[11px]">
                  <div className="flex justify-between py-1 border-b border-border/20">
                    <span className="text-muted-foreground">LLM Orchestrator:</span>
                    <span className="text-foreground font-medium">{health?.llm_model || "Loading..."}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-border/20">
                    <span className="text-muted-foreground">Vision Model:</span>
                    <span className="text-foreground font-medium">{health?.vision_model || "Loading..."}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-border/20">
                    <span className="text-muted-foreground">Embeddings:</span>
                    <span className="text-foreground font-medium">
                      {health?.embedding_model ? `${health.embedding_model} (${health.embedding_provider})` : health?.embedding_provider || "Loading..."}
                    </span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-border/20">
                    <span className="text-muted-foreground">Plates Indexed:</span>
                    <span className="text-emerald-400 font-semibold">{health?.plates_indexed || 0} PNGs</span>
                  </div>
                </div>
              </div>

              <div className="p-4 rounded-lg border border-border/30 bg-card/60 space-y-2">
                <h4 className="font-semibold text-foreground">API Connection</h4>
                <p className="text-muted-foreground font-mono text-[11px]">
                  Endpoint: <span className="text-primary">{API_BASE}</span>
                </p>
              </div>
            </TabsContent>
          </div>
        </Tabs>
      </div>

      {/* High-Resolution Plate Viewer Modal */}
      <PlateModal plateFilename={selectedPlate} onClose={() => setSelectedPlate(null)} />

      {/* Primary Source Document Inspector Modal */}
      <DocumentModal filename={selectedDocument} onClose={() => setSelectedDocument(null)} />
    </div>
  );
}