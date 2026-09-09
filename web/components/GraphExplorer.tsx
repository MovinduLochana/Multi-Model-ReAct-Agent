"use client";

import React, { useEffect, useState } from "react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { fetchGraph, GraphData, GraphNode, GraphEdge } from "@/lib/api";
import {
  Network,
  Search,
  Users,
  Building,
  MapPin,
  Shield,
  Skull,
  Scroll,
  Swords,
  Layers,
  Loader2,
  ArrowRight,
  MessageSquarePlus,
} from "lucide-react";

interface GraphExplorerProps {
  onEntityQuery: (entityName: string) => void;
  onSelectDocument: (filename: string) => void;
}

export function GraphExplorer({ onEntityQuery, onSelectDocument }: GraphExplorerProps) {
  const [searchTerm, setSearchTerm] = useState("House Morvain");
  const [depth, setDepth] = useState(1);
  const [graphData, setGraphData] = useState<GraphData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);

  const loadGraph = (query: string, d: number) => {
    setLoading(true);
    setError(null);
    fetchGraph(query || undefined, d)
      .then((data) => {
        setGraphData(data);
        if (data.nodes.length > 0) {
          setSelectedNode(data.nodes[0]);
        } else {
          setSelectedNode(null);
        }
      })
      .catch((err) => {
        setError(err.message || "Failed to load Knowledge Graph.");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    loadGraph("House Morvain", 1);
  }, []);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadGraph(searchTerm, depth);
  };

  const getNodeIcon = (type?: string) => {
    switch (type) {
      case "Character":
        return <Users className="size-3.5 text-amber-400" />;
      case "Faction":
        return <Building className="size-3.5 text-sky-400" />;
      case "Location":
        return <MapPin className="size-3.5 text-emerald-400" />;
      case "Artifact":
        return <Shield className="size-3.5 text-purple-400" />;
      case "Creature":
        return <Skull className="size-3.5 text-rose-400" />;
      case "Accord":
        return <Scroll className="size-3.5 text-cyan-400" />;
      case "Conflict":
        return <Swords className="size-3.5 text-orange-400" />;
      default:
        return <Layers className="size-3.5 text-muted-foreground" />;
    }
  };

  const getNodeBadgeStyle = (type?: string) => {
    switch (type) {
      case "Character":
        return "border-amber-500/30 bg-amber-500/10 text-amber-300";
      case "Faction":
        return "border-sky-500/30 bg-sky-500/10 text-sky-300";
      case "Location":
        return "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";
      case "Artifact":
        return "border-purple-500/30 bg-purple-500/10 text-purple-300";
      case "Creature":
        return "border-rose-500/30 bg-rose-500/10 text-rose-300";
      case "Accord":
        return "border-cyan-500/30 bg-cyan-500/10 text-cyan-300";
      case "Conflict":
        return "border-orange-500/30 bg-orange-500/10 text-orange-300";
      default:
        return "border-border bg-muted text-muted-foreground";
    }
  };

  return (
    <div className="flex flex-col h-full space-y-4">
      {/* Search Bar */}
      <form onSubmit={handleSearch} className="space-y-2">
        <div className="flex gap-2">
          <Input
            placeholder="Search entity (e.g. House Morvain, Hesper)..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="h-9 text-xs font-sans bg-background/80"
          />
          <Button type="submit" size="sm" className="h-9 px-3 text-xs gap-1">
            {loading ? <Loader2 className="size-3.5 animate-spin" /> : <Search className="size-3.5" />}
            Filter
          </Button>
        </div>

        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <div className="flex items-center gap-1.5">
            <span>Hop Depth:</span>
            {[1, 2].map((d) => (
              <TooltipProvider key={d}>
                <Tooltip>
                  <TooltipTrigger
                    render={
                      <Button
                        type="button"
                        variant={depth === d ? "default" : "outline"}
                        size="sm"
                        className="h-6 px-2 text-[11px]"
                        onClick={() => {
                          setDepth(d);
                          loadGraph(searchTerm, d);
                        }}
                      >
                        {d} {d === 1 ? "Hop" : "Hops"}
                      </Button>
                    }
                  />
                  <TooltipContent side="bottom">
                    <p className="text-xs">
                      {d === 1
                        ? "Show direct 1st-degree connections (characters, relics, factions)"
                        : "Deep 2-hop traversal across factions, locations, and historical events"}
                    </p>
                  </TooltipContent>
                </Tooltip>
              </TooltipProvider>
            ))}
          </div>

          {graphData && (
            <span className="font-mono text-[11px]">
              {graphData.nodes.length} nodes · {graphData.edges.length} edges
            </span>
          )}
        </div>
      </form>

      {/* Main Graph Content */}
      {loading ? (
        <div className="flex-1 flex flex-col items-center justify-center text-muted-foreground gap-2 py-16">
          <Loader2 className="size-6 animate-spin text-primary" />
          <span className="text-xs">Traversing NetworkX Knowledge Graph...</span>
        </div>
      ) : error ? (
        <div className="p-4 rounded-lg border border-destructive/30 bg-destructive/10 text-destructive text-xs">
          {error}
        </div>
      ) : graphData && graphData.nodes.length === 0 ? (
        <div className="flex-1 flex items-center justify-center text-xs text-muted-foreground py-12">
          No matching entities found in Knowledge Graph.
        </div>
      ) : (
        <div className="flex-1 grid grid-cols-1 md:grid-cols-12 gap-3 min-h-0 overflow-hidden">
          {/* Nodes List */}
          <div className="md:col-span-5 flex flex-col rounded-lg border border-border/40 bg-card/50 overflow-hidden">
            <div className="p-2.5 border-b border-border/30 bg-muted/40 font-mono text-xs font-semibold text-foreground/80 flex items-center justify-between shrink-0">
              <span>Connected Entities</span>
              <span className="text-[10px] text-muted-foreground font-normal">Click to inspect</span>
            </div>
            <div className="flex-1 p-2 space-y-1.5 overflow-y-auto overflow-x-hidden max-h-[500px]">
              {graphData?.nodes.map((node) => (
                <div
                  key={node.id}
                  onClick={() => setSelectedNode(node)}
                  className={`flex items-center justify-between gap-2 p-2 rounded-md cursor-pointer transition-all border text-xs ${
                    selectedNode?.id === node.id
                      ? "border-primary bg-primary/10 text-primary"
                      : "border-transparent hover:bg-muted/60 text-foreground/90"
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0 flex-1">
                    <span className="shrink-0">{getNodeIcon(node.type)}</span>
                    <span className="font-medium truncate text-xs" title={node.name || node.id}>
                      {node.name || node.id}
                    </span>
                  </div>
                  <Badge variant="outline" className={`text-[10px] px-1.5 py-0 shrink-0 ${getNodeBadgeStyle(node.type)}`}>
                    {node.type || "Entity"}
                  </Badge>
                </div>
              ))}
            </div>
          </div>

          {/* Node Inspector & Relationships */}
          <div className="md:col-span-7 flex flex-col rounded-lg border border-border/40 bg-card/50 overflow-hidden">
            <div className="p-2.5 border-b border-border/30 bg-muted/40 font-mono text-xs font-semibold text-foreground/80 shrink-0">
              Entity Details & Relationships
            </div>
            <div className="flex-1 p-3.5 space-y-3 overflow-y-auto overflow-x-hidden max-h-[500px]">
              {selectedNode ? (
                <>
                  <div className="space-y-2 pb-2 border-b border-border/20">
                    <div className="flex items-center justify-between gap-2 flex-wrap">
                      <h4 className="font-semibold text-sm text-foreground break-words">{selectedNode.name || selectedNode.id}</h4>
                      <Badge variant="outline" className={`text-xs ${getNodeBadgeStyle(selectedNode.type)}`}>
                        {selectedNode.type}
                      </Badge>
                    </div>

                    {selectedNode.role && (
                      <p className="text-[11px] text-muted-foreground">
                        <span className="font-medium text-foreground/80">Role:</span> {selectedNode.role}
                      </p>
                    )}

                    {selectedNode.status && (
                      <p className="text-[11px] text-muted-foreground">
                        <span className="font-medium text-foreground/80">Status:</span> {selectedNode.status}
                      </p>
                    )}

                    {selectedNode.source_file && (
                      <p className="text-[11px] font-mono text-muted-foreground">
                        Source dossier:{" "}
                        <TooltipProvider>
                          <Tooltip>
                            <TooltipTrigger
                              render={
                                <span
                                  onClick={() => onSelectDocument(selectedNode.source_file!)}
                                  className="text-primary hover:underline cursor-pointer"
                                >
                                  {selectedNode.source_file}
                                </span>
                              }
                            />
                            <TooltipContent side="top">
                              <p className="text-xs">Inspect full primary source document: {selectedNode.source_file}</p>
                            </TooltipContent>
                          </Tooltip>
                        </TooltipProvider>
                      </p>
                    )}

                    <TooltipProvider>
                      <Tooltip>
                        <TooltipTrigger
                          render={
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => onEntityQuery(`What is the historical significance and lore of ${selectedNode.name || selectedNode.id}?`)}
                              className="mt-1.5 w-full h-8 text-xs flex items-center justify-center gap-1.5 border-primary/30 text-primary hover:bg-primary/10"
                            >
                              <MessageSquarePlus className="size-3.5" />
                              Ask Agent about {selectedNode.name || selectedNode.id}
                            </Button>
                          }
                        />
                        <TooltipContent side="top">
                          <p className="text-xs">Dispatch query about {selectedNode.name || selectedNode.id} to Chief Archivist</p>
                        </TooltipContent>
                      </Tooltip>
                    </TooltipProvider>
                  </div>

                  {/* Edges associated with selectedNode */}
                  <div className="space-y-2">
                    <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                      Relationships (
                      {
                        graphData?.edges.filter(
                          (e) => e.source === selectedNode.id || e.target === selectedNode.id
                        ).length
                      }
                      )
                    </p>

                    <div className="space-y-2">
                      {graphData?.edges
                        .filter((e) => e.source === selectedNode.id || e.target === selectedNode.id)
                        .map((edge, idx) => {
                          const isSource = edge.source === selectedNode.id;
                          const otherNode = isSource ? edge.target : edge.source;
                          return (
                            <div
                              key={idx}
                              className="p-2.5 rounded-lg bg-background/70 border border-border/30 text-xs space-y-1.5 hover:border-primary/30 transition-colors"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <Badge variant="outline" className="font-mono text-[10px] px-2 py-0.5 border-primary/30 bg-primary/10 text-primary font-semibold">
                                  {edge.relation}
                                </Badge>
                                <span className="text-[10px] font-mono text-muted-foreground px-1.5 py-0.5 rounded bg-muted/50 border border-border/20 shrink-0">
                                  {isSource ? "Outgoing →" : "← Incoming"}
                                </span>
                              </div>
                              <div
                                onClick={() => {
                                  const targetNode = graphData?.nodes.find((n) => n.id === otherNode);
                                  if (targetNode) setSelectedNode(targetNode);
                                }}
                                className="flex items-center gap-1.5 text-foreground/90 font-medium text-xs hover:text-primary cursor-pointer transition-colors pt-0.5"
                              >
                                <ArrowRight className="size-3.5 text-primary shrink-0" />
                                <span className="break-words underline-offset-2 hover:underline">{otherNode}</span>
                              </div>
                              {edge.evidence && (
                                <p className="text-[11px] text-muted-foreground italic pl-5 border-l border-border/30 break-words leading-tight">
                                  {edge.evidence}
                                </p>
                              )}
                            </div>
                          );
                        })}
                    </div>
                  </div>
                </>
              ) : (
                <p className="text-xs text-muted-foreground text-center py-8">Select an entity to view details</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}