"use client";

import React, { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { getPlateUrl } from "@/lib/api";
import {
  Brain,
  Network,
  Search,
  FileText,
  Eye,
  ChevronRight,
  Sparkles,
  ExternalLink,
  Layers,
} from "lucide-react";

export interface AgentStep {
  type: "THOUGHT" | "ACTION" | "OBSERVATION" | "FINAL_ANSWER" | "ERROR";
  tool?: string;
  query?: string;
  thought?: string;
  raw_args?: Record<string, any>;
  content?: string;
  plate_images?: string[];
  timestamp?: string;
}

interface AgentStepCardProps {
  steps: AgentStep[];
  onSelectPlate: (filename: string) => void;
  onSelectDocument: (filename: string) => void;
}

export function AgentStepCard({
  steps,
  onSelectPlate,
  onSelectDocument,
}: AgentStepCardProps) {
  if (!steps || steps.length === 0) return null;

  const getToolIcon = (tool?: string) => {
    switch (tool) {
      case "traverse_knowledge_graph":
        return <Network className="size-4 text-purple-400" />;
      case "search_ashen_archives":
        return <Search className="size-4 text-sky-400" />;
      case "read_full_document":
        return <FileText className="size-4 text-amber-400" />;
      case "analyze_visual_evidence":
        return <Eye className="size-4 text-emerald-400" />;
      default:
        return <Layers className="size-4 text-muted-foreground" />;
    }
  };

  const getToolBadgeColor = (tool?: string) => {
    switch (tool) {
      case "traverse_knowledge_graph":
        return "border-purple-500/30 bg-purple-500/10 text-purple-300";
      case "search_ashen_archives":
        return "border-sky-500/30 bg-sky-500/10 text-sky-300";
      case "read_full_document":
        return "border-amber-500/30 bg-amber-500/10 text-amber-300";
      case "analyze_visual_evidence":
        return "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";
      default:
        return "border-border bg-muted/40 text-muted-foreground";
    }
  };

  const getToolDescription = (tool?: string) => {
    switch (tool) {
      case "traverse_knowledge_graph":
        return "Queries Neo4j Aura / NetworkX for multi-hop entity relationships and graph hops";
      case "search_ashen_archives":
        return "Dense vector retrieval across 2,300+ chunked archive documents in ChromaDB";
      case "read_full_document":
        return "Anti-truncation protocol: reads full primary source dossier to verify exact details";
      case "analyze_visual_evidence":
        return "Multimodal Vision Model (VLM) analyzes high-res heraldic badges and architecture plates";
      default:
        return "Archive agent tool invocation";
    }
  };

  return (
    <div className="space-y-3 my-4">
      {steps.map((step, idx) => {
        if (step.type === "ACTION") {
          return (
            <Card key={idx} className="bg-card/70 border-border/50 shadow-xs overflow-hidden">
              <CardContent className="p-3.5 space-y-2.5">
                {/* Agent Thought / Rationale */}
                {step.thought && (
                  <div className="flex items-start gap-2 text-xs text-muted-foreground bg-background/50 p-2.5 rounded-md border border-border/20">
                    <TooltipProvider>
                      <Tooltip>
                        <TooltipTrigger
                          render={
                            <span className="cursor-help shrink-0 mt-0.5 inline-flex">
                              <Brain className="size-4 text-amber-300" />
                            </span>
                          }
                        />
                        <TooltipContent side="top">
                          <p className="text-xs">Agent internal thought & reasoning step</p>
                        </TooltipContent>
                      </Tooltip>
                    </TooltipProvider>
                    <span className="leading-relaxed italic">{step.thought}</span>
                  </div>
                )}

                {/* Tool Action Row */}
                <div className="flex flex-wrap items-center gap-2">
                  <TooltipProvider>
                    <Tooltip>
                      <TooltipTrigger
                        render={
                          <Badge
                            variant="outline"
                            className={`flex items-center gap-1.5 px-2.5 py-1 text-xs font-mono font-medium rounded-md cursor-help ${getToolBadgeColor(
                              step.tool
                            )}`}
                          >
                            {getToolIcon(step.tool)}
                            <span>{step.tool}</span>
                          </Badge>
                        }
                      />
                      <TooltipContent side="top">
                        <p className="text-xs">{getToolDescription(step.tool)}</p>
                      </TooltipContent>
                    </Tooltip>
                  </TooltipProvider>

                  {step.query && (
                    <span className="text-xs font-mono px-2 py-0.5 rounded bg-muted/60 text-foreground/80 border border-border/20 max-w-md truncate">
                      query: &quot;{step.query}&quot;
                    </span>
                  )}
                </div>
              </CardContent>
            </Card>
          );
        }

        if (step.type === "OBSERVATION") {
          return (
            <div key={idx} className="pl-4 border-l-2 border-primary/20 space-y-2">
              <Accordion defaultValue={["observation"]} className="w-full">
                <AccordionItem value="observation" className="border-border/30">
                  <AccordionTrigger className="text-xs font-mono py-1.5 text-muted-foreground hover:text-foreground">
                    <div className="flex items-center gap-1.5">
                      <ChevronRight className="size-3 text-primary" />
                      <span>Observation from</span>
                      <span className="font-semibold text-foreground/90">{step.tool}</span>
                    </div>
                  </AccordionTrigger>
                  <AccordionContent className="pt-2 text-xs">
                    <div className="rounded-md bg-background/90 p-3 font-mono text-xs border border-border/30 text-foreground/80 whitespace-pre-wrap max-h-60 overflow-y-auto leading-relaxed">
                      {step.content}
                    </div>

                    {/* Detected Visual Plates Showcase */}
                    {step.plate_images && step.plate_images.length > 0 && (
                      <div className="mt-3 space-y-2">
                        <div className="flex items-center gap-1 text-xs font-semibold text-primary uppercase tracking-wider">
                          <Eye className="size-3.5" />
                          <span>Detected Visual Plates ({step.plate_images.length})</span>
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          {step.plate_images.map((plate, pIdx) => (
                            <div
                              key={pIdx}
                              onClick={() => onSelectPlate(plate)}
                              className="group flex items-center gap-2.5 p-2 rounded-lg border border-border/40 bg-card hover:bg-muted/50 cursor-pointer transition-all hover:border-primary/40 shadow-xs"
                            >
                              {/* eslint-disable-next-line @next/next/no-img-element */}
                              <img
                                src={getPlateUrl(plate)}
                                alt={plate}
                                className="size-12 rounded object-cover border border-border/20 group-hover:scale-105 transition-transform"
                                loading="lazy"
                              />
                              <div className="overflow-hidden flex-1">
                                <p className="text-xs font-mono font-medium truncate text-foreground group-hover:text-primary">
                                  {plate}
                                </p>
                                <p className="text-[10px] text-muted-foreground flex items-center gap-1 mt-0.5">
                                  <span>Click to inspect plate</span>
                                  <ExternalLink className="size-2.5" />
                                </p>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </AccordionContent>
                </AccordionItem>
              </Accordion>
            </div>
          );
        }

        return null;
      })}
    </div>
  );
}