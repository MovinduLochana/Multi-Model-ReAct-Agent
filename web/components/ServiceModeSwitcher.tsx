"use client";

import React, { useState, useEffect } from "react";
import {
  fetchServices,
  updateServices,
  ServiceState,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  Cloud,
  HardDrive,
  SlidersHorizontal,
  Database,
  Layers,
  Network,
  Cpu,
  RefreshCw,
  CheckCircle2,
  Lock,
  Compass,
} from "lucide-react";

interface ServiceModeSwitcherProps {
  onModeChanged?: (newState: ServiceState) => void;
  maxSteps?: number;
  onStepsChange?: (steps: number) => void;
}

export function ServiceModeSwitcher({
  onModeChanged,
  maxSteps = 15,
  onStepsChange,
}: ServiceModeSwitcherProps) {
  const [serviceState, setServiceState] = useState<ServiceState | null>(null);
  const [loading, setLoading] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [autoSyncEmbeddings, setAutoSyncEmbeddings] = useState(true);

  const loadState = async () => {
    try {
      const data = await fetchServices();
      setServiceState(data);
    } catch (e) {
      console.error("Failed to load service state:", e);
    }
  };

  useEffect(() => {
    loadState();
  }, []);

  const handleMasterToggle = async (targetMode: "cloud" | "local") => {
    setLoading(true);
    try {
      const updated = await updateServices({ master_mode: targetMode });
      setServiceState(updated);
      if (onModeChanged) onModeChanged(updated);
    } catch (e) {
      console.error("Failed to switch master mode:", e);
    } finally {
      setLoading(false);
    }
  };

  const handleIndividualToggle = async (
    service: "vector_db" | "embeddings" | "knowledge_graph",
    newMode: "cloud" | "local"
  ) => {
    setLoading(true);
    try {
      const updated = await updateServices({
        service,
        mode: newMode,
        auto_sync: autoSyncEmbeddings,
      });
      setServiceState(updated);
      if (onModeChanged) onModeChanged(updated);
    } catch (e) {
      console.error(`Failed to switch service ${service}:`, e);
    } finally {
      setLoading(false);
    }
  };

  if (!serviceState) {
    return (
      <div className="flex items-center gap-1 text-xs text-muted-foreground">
        <RefreshCw className="size-3 animate-spin" />
      </div>
    );
  }

  const masterMode = serviceState.master_mode;
  const isAllCloud = masterMode === "cloud";
  const isAllLocal = masterMode === "local";
  const isCustom = masterMode === "custom";

  return (
    <div className="flex items-center gap-1.5 bg-muted/40 border border-border/50 rounded-lg p-0.5">
      {/* Quick Master Switch */}
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger
            render={
              <button
                type="button"
                onClick={() => handleMasterToggle("cloud")}
                disabled={loading}
                className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium transition-all ${
                  isAllCloud
                    ? "bg-primary text-primary-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground hover:bg-muted/60"
                }`}
              >
                <Cloud className="size-3.5" />
                <span>Cloud</span>
              </button>
            }
          />
          <TooltipContent side="bottom">
            <p className="text-xs">Switch all services to Cloud (Chroma Cloud, Voyage AI, Neo4j Aura)</p>
          </TooltipContent>
        </Tooltip>
      </TooltipProvider>

      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger
            render={
              <button
                type="button"
                onClick={() => handleMasterToggle("local")}
                disabled={loading}
                className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium transition-all ${
                  isAllLocal
                    ? "bg-primary text-primary-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground hover:bg-muted/60"
                }`}
              >
                <HardDrive className="size-3.5" />
                <span>Local</span>
              </button>
            }
          />
          <TooltipContent side="bottom">
            <p className="text-xs">Switch all services to Local (Local ChromaDB, Local ONNX MiniLM, Local NetworkX)</p>
          </TooltipContent>
        </Tooltip>
      </TooltipProvider>

      {isCustom && (
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger
              render={
                <Badge
                  variant="outline"
                  className="text-[10px] px-1.5 py-0 border-amber-500/40 bg-amber-500/10 text-amber-300 gap-1 cursor-help"
                >
                  Custom
                </Badge>
              }
            />
            <TooltipContent side="bottom">
              <p className="text-xs">Hybrid mode: individual services configured independently</p>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      )}

      {/* Individual Service Configuration Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger
              render={
                <DialogTrigger
                  render={
                    <Button
                      variant="ghost"
                      size="sm"
                      className="h-7 w-7 p-0 text-muted-foreground hover:text-foreground hover:bg-muted"
                    >
                      <SlidersHorizontal className="size-3.5" />
                    </Button>
                  }
                />
              }
            />
            <TooltipContent side="bottom">
              <p className="text-xs">Configure individual service targets and reasoning step budget</p>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
        <DialogContent className="max-w-md border-border/60 bg-card/95 backdrop-blur-xl p-5 shadow-2xl">
          <DialogHeader className="pb-2 border-b border-border/40">
            <div className="flex items-center justify-between">
              <DialogTitle className="text-base font-semibold flex items-center gap-2">
                <SlidersHorizontal className="size-4 text-primary" />
                Service Configuration
              </DialogTitle>
              <Badge
                variant="outline"
                className={`text-[11px] uppercase tracking-wider ${
                  isAllCloud
                    ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                    : isAllLocal
                    ? "border-cyan-500/40 bg-cyan-500/10 text-cyan-300"
                    : "border-amber-500/40 bg-amber-500/10 text-amber-300"
                }`}
              >
                {isAllCloud ? "All Cloud" : isAllLocal ? "All Local" : "Hybrid Mode"}
              </Badge>
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              Toggle individual services between Cloud endpoints and Local offline stores.
            </p>
          </DialogHeader>

          <div className="space-y-3.5 py-2">
            {/* Master Preset Buttons */}
            <div className="grid grid-cols-2 gap-2 pb-1">
              <Button
                variant={isAllCloud ? "default" : "outline"}
                size="sm"
                onClick={() => handleMasterToggle("cloud")}
                disabled={loading}
                className="gap-2 text-xs h-9 justify-center"
              >
                <Cloud className="size-3.5" />
                All Cloud Mode
              </Button>
              <Button
                variant={isAllLocal ? "default" : "outline"}
                size="sm"
                onClick={() => handleMasterToggle("local")}
                disabled={loading}
                className="gap-2 text-xs h-9 justify-center"
              >
                <HardDrive className="size-3.5" />
                All Local Mode
              </Button>
            </div>

            {/* Service 1: Vector Database */}
            <div className="flex items-center justify-between p-3 rounded-lg border border-border/50 bg-muted/20">
              <div className="flex items-start gap-3">
                <div className="p-1.5 rounded-md bg-blue-500/10 border border-blue-500/20 text-blue-400 mt-0.5">
                  <Database className="size-4" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold">Vector Database</span>
                    <Badge
                      variant="outline"
                      className={`text-[10px] px-1 py-0 ${
                        serviceState.services.vector_db.active_mode === "cloud"
                          ? "border-blue-500/30 text-blue-300"
                          : "border-slate-500/30 text-slate-300"
                      }`}
                    >
                      {serviceState.services.vector_db.active_mode.toUpperCase()}
                    </Badge>
                  </div>
                  <p className="text-[11px] text-muted-foreground mt-0.5">
                    {serviceState.services.vector_db.active_mode === "cloud"
                      ? "Chroma Cloud (api.trychroma.com • 2,325 chunks)"
                      : "Local ChromaDB (./chroma_db • 2,311 chunks)"}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[11px] text-muted-foreground">
                  {serviceState.services.vector_db.active_mode === "cloud" ? "Cloud" : "Local"}
                </span>
                <Switch
                  checked={serviceState.services.vector_db.active_mode === "cloud"}
                  onCheckedChange={(checked) =>
                    handleIndividualToggle("vector_db", checked ? "cloud" : "local")
                  }
                  disabled={loading}
                />
              </div>
            </div>

            {/* Service 2: Embedding Model */}
            <div className="flex items-center justify-between p-3 rounded-lg border border-border/50 bg-muted/20">
              <div className="flex items-start gap-3">
                <div className="p-1.5 rounded-md bg-purple-500/10 border border-purple-500/20 text-purple-400 mt-0.5">
                  <Layers className="size-4" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold">Embedding Model</span>
                    <Badge
                      variant="outline"
                      className={`text-[10px] px-1 py-0 ${
                        serviceState.services.embeddings.active_mode === "cloud"
                          ? "border-purple-500/30 text-purple-300"
                          : "border-slate-500/30 text-slate-300"
                      }`}
                    >
                      {serviceState.services.embeddings.active_mode.toUpperCase()}
                    </Badge>
                  </div>
                  <p className="text-[11px] text-muted-foreground mt-0.5">
                    {serviceState.services.embeddings.active_mode === "cloud"
                      ? "Voyage AI voyage-4-large (1024-dim via OpenRouter)"
                      : "Local ONNX all-MiniLM-L6-v2 (384-dim CPU)"}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[11px] text-muted-foreground">
                  {serviceState.services.embeddings.active_mode === "cloud" ? "Cloud" : "Local"}
                </span>
                <Switch
                  checked={serviceState.services.embeddings.active_mode === "cloud"}
                  onCheckedChange={(checked) =>
                    handleIndividualToggle("embeddings", checked ? "cloud" : "local")
                  }
                  disabled={loading}
                />
              </div>
            </div>

            {/* Service 3: Knowledge Graph */}
            <div className="flex items-center justify-between p-3 rounded-lg border border-border/50 bg-muted/20">
              <div className="flex items-start gap-3">
                <div className="p-1.5 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 mt-0.5">
                  <Network className="size-4" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold">Knowledge Graph</span>
                    <Badge
                      variant="outline"
                      className={`text-[10px] px-1 py-0 ${
                        serviceState.services.knowledge_graph.active_mode === "cloud"
                          ? "border-emerald-500/30 text-emerald-300"
                          : "border-slate-500/30 text-slate-300"
                      }`}
                    >
                      {serviceState.services.knowledge_graph.active_mode.toUpperCase()}
                    </Badge>
                  </div>
                  <p className="text-[11px] text-muted-foreground mt-0.5">
                    {serviceState.services.knowledge_graph.active_mode === "cloud"
                      ? "Neo4j Aura (neo4j+s://f3f4ab7c...)"
                      : "Local NetworkX (ashen_knowledge_graph.json)"}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[11px] text-muted-foreground">
                  {serviceState.services.knowledge_graph.active_mode === "cloud" ? "Cloud" : "Local"}
                </span>
                <Switch
                  checked={serviceState.services.knowledge_graph.active_mode === "cloud"}
                  onCheckedChange={(checked) =>
                    handleIndividualToggle("knowledge_graph", checked ? "cloud" : "local")
                  }
                  disabled={loading}
                />
              </div>
            </div>

            {/* Service 4: LLM Reasoning (Permanent Online) */}
            <div className="flex items-center justify-between p-3 rounded-lg border border-border/30 bg-muted/10 opacity-85">
              <div className="flex items-start gap-3">
                <div className="p-1.5 rounded-md bg-amber-500/10 border border-amber-500/20 text-amber-400 mt-0.5">
                  <Cpu className="size-4" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold">LLM Orchestrator</span>
                    <Badge variant="outline" className="text-[10px] px-1 py-0 border-amber-500/30 text-amber-300 gap-0.5">
                      <Lock className="size-2.5" />
                      ALWAYS ONLINE
                    </Badge>
                  </div>
                  <p className="text-[11px] text-muted-foreground mt-0.5">
                    OpenRouter ({serviceState.services.llm.target})
                  </p>
                </div>
              </div>
              <Badge variant="outline" className="text-xs text-muted-foreground border-border/40">
                Online Only
              </Badge>
            </div>

            {/* Max Reasoning Steps Setting */}
            <div className="flex items-center justify-between p-3 rounded-lg border border-border/50 bg-muted/20">
              <div className="flex items-start gap-3">
                <div className="p-1.5 rounded-md bg-amber-500/10 border border-amber-500/20 text-amber-400 mt-0.5">
                  <Compass className="size-4" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold">Max Reasoning Steps</span>
                    <Badge variant="outline" className="text-[10px] px-1.5 py-0 border-primary/30 text-primary">
                      {maxSteps} Steps
                    </Badge>
                  </div>
                  <p className="text-[11px] text-muted-foreground mt-0.5">
                    Multi-hop iteration limit for deep reasoning queries.
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-1">
                {[10, 15, 20, 25].map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => onStepsChange && onStepsChange(s)}
                    className={`px-2 py-0.5 text-xs rounded border transition-all ${
                      maxSteps === s
                        ? "bg-primary text-primary-foreground border-primary font-medium shadow-xs"
                        : "bg-muted/40 border-border/40 text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>

            {/* Auto-Sync Dimension Protection Hint */}
            <div className="flex items-center justify-between pt-1 text-[11px] text-muted-foreground">
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="size-3 text-emerald-400" />
                Auto-sync embeddings with vector store
              </span>
              <Switch
                size="sm"
                checked={autoSyncEmbeddings}
                onCheckedChange={setAutoSyncEmbeddings}
              />
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
