"use client";

import React from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { getPlateUrl } from "@/lib/api";
import { Image as ImageIcon, ExternalLink, Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

interface PlateModalProps {
  plateFilename: string | null;
  onClose: () => void;
}

export function PlateModal({ plateFilename, onClose }: PlateModalProps) {
  if (!plateFilename) return null;

  const plateUrl = getPlateUrl(plateFilename);
  const cleanTitle = plateFilename
    .replace(/^plate_\d+_/, "")
    .replace(/^atmo_/, "")
    .replace(/\.png$/i, "")
    .replace(/_/g, " ")
    .toUpperCase();

  return (
    <Dialog open={!!plateFilename} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-2xl bg-card border-border/40 p-6">
        <DialogHeader className="space-y-2">
          <div className="flex items-center justify-between pr-6">
            <Badge variant="outline" className="text-xs uppercase tracking-wider text-primary border-primary/30">
              Visual Archive Plate
            </Badge>
            <span className="text-xs font-mono text-muted-foreground">{plateFilename}</span>
          </div>
          <DialogTitle className="text-lg font-semibold tracking-tight text-foreground flex items-center gap-2">
            <ImageIcon className="size-5 text-primary" />
            {cleanTitle}
          </DialogTitle>
          <DialogDescription className="text-xs text-muted-foreground">
            Original pictorial plate retrieved from the Ashen Era Archive dossiers.
          </DialogDescription>
        </DialogHeader>

        <div className="mt-4 overflow-hidden rounded-lg border border-border/30 bg-background/50 flex items-center justify-center p-2 min-h-[300px]">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={plateUrl}
            alt={plateFilename}
            className="max-h-[500px] w-auto rounded object-contain shadow-md"
            loading="lazy"
          />
        </div>

        <div className="mt-4 flex items-center justify-between text-xs text-muted-foreground">
          <span>Source: Ashen Codex & Wiki Plates</span>
          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger
                render={
                  <a
                    href={plateUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-primary hover:underline"
                  >
                    Open raw image <ExternalLink className="size-3" />
                  </a>
                }
              />
              <TooltipContent side="top">
                <p className="text-xs">Open full-resolution PNG image in a new browser tab</p>
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>
        </div>
      </DialogContent>
    </Dialog>
  );
}