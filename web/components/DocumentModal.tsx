"use client";

import React, { useEffect, useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import { fetchDocument } from "@/lib/api";
import { FileText, Copy, Check, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

interface DocumentModalProps {
  filename: string | null;
  onClose: () => void;
}

export function DocumentModal({ filename, onClose }: DocumentModalProps) {
  const [content, setContent] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!filename) {
      setContent(null);
      setError(null);
      return;
    }

    let isMounted = true;
    setLoading(true);
    setError(null);

    fetchDocument(filename)
      .then((data) => {
        if (isMounted) setContent(data.content);
      })
      .catch((err) => {
        if (isMounted) setError(err.message || "Failed to load document.");
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [filename]);

  const handleCopy = () => {
    if (content) {
      navigator.clipboard.writeText(content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  if (!filename) return null;

  return (
    <Dialog open={!!filename} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-3xl bg-card border-border/40 p-6">
        <DialogHeader className="space-y-2">
          <div className="flex items-center justify-between pr-6">
            <Badge variant="outline" className="text-xs uppercase tracking-wider text-amber-400 border-amber-400/30">
              Archival Source Record
            </Badge>
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger
                  render={
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={handleCopy}
                      className="h-7 text-xs flex items-center gap-1 text-muted-foreground hover:text-foreground"
                    >
                      {copied ? <Check className="size-3 text-emerald-400" /> : <Copy className="size-3" />}
                      {copied ? "Copied" : "Copy text"}
                    </Button>
                  }
                />
                <TooltipContent side="left">
                  <p className="text-xs">Copy full un-truncated markdown dossier to clipboard</p>
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          </div>
          <DialogTitle className="text-base font-mono font-medium tracking-tight text-foreground flex items-center gap-2">
            <FileText className="size-4 text-amber-400" />
            {filename}
          </DialogTitle>
          <DialogDescription className="text-xs text-muted-foreground">
            Complete un-truncated primary source document from the Ashen Era Archive.
          </DialogDescription>
        </DialogHeader>

        <div className="mt-3 rounded-lg border border-border/30 bg-background/80 p-4 font-mono text-xs leading-relaxed max-h-[500px] overflow-y-auto">
          {loading ? (
            <div className="flex items-center justify-center py-16 text-muted-foreground gap-2">
              <Loader2 className="size-5 animate-spin text-primary" />
              <span>Retrieving archive dossier...</span>
            </div>
          ) : error ? (
            <div className="py-8 text-center text-rose-400">
              {error}
            </div>
          ) : (
            <pre className="whitespace-pre-wrap font-sans text-xs text-foreground/90">{content}</pre>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}