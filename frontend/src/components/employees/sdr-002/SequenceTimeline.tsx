"use client";

import { Check, Mail, Clock } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

interface SequenceStep {
  step: number;
  message_type: string;
  recommended_send_day: number;
}

interface SequenceTimelineProps {
  schedule: SequenceStep[];
  currentStep?: number;
}

const MESSAGE_TYPE_LABELS: Record<string, string> = {
  cold_email: "Cold Email",
  email_followup_1: "Follow-Up #1",
  email_followup_2: "Follow-Up #2",
  email_breakup: "Break-Up",
};

export function SequenceTimeline({ schedule, currentStep = 0 }: SequenceTimelineProps) {
  return (
    <div className="relative flex flex-col gap-0">
      {schedule.map((step, index) => {
        const isComplete = step.step < currentStep;
        const isActive = step.step === currentStep;
        const isLast = index === schedule.length - 1;
        const label = MESSAGE_TYPE_LABELS[step.message_type] ?? step.message_type;
        const dayLabel = step.recommended_send_day === 0 ? "Day 0" : `+${step.recommended_send_day} days`;

        return (
          <div key={step.step} className="flex gap-4">
            {/* Connector column */}
            <div className="flex flex-col items-center">
              <div
                className={cn(
                  "flex h-8 w-8 shrink-0 items-center justify-center rounded-full border-2 text-xs font-bold z-10",
                  isComplete
                    ? "border-green-500 bg-green-500 text-white"
                    : isActive
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-muted text-muted-foreground",
                )}
              >
                {isComplete ? (
                  <Check className="h-4 w-4" />
                ) : (
                  <Mail className="h-3.5 w-3.5" />
                )}
              </div>
              {!isLast && (
                <div
                  className={cn(
                    "w-0.5 flex-1 mt-1",
                    isComplete ? "bg-green-500" : "bg-border",
                  )}
                  style={{ minHeight: "2rem" }}
                />
              )}
            </div>

            {/* Content column */}
            <div className={cn("pb-6 flex-1", isLast && "pb-0")}>
              <div className="flex items-center gap-2 mb-0.5">
                <span
                  className={cn(
                    "text-sm font-medium",
                    isComplete
                      ? "text-muted-foreground line-through"
                      : isActive
                      ? "text-foreground"
                      : "text-muted-foreground",
                  )}
                >
                  {label}
                </span>
                <Badge
                  variant={
                    isComplete
                      ? "success"
                      : isActive
                      ? "info"
                      : "muted"
                  }
                  className="text-xs"
                >
                  {dayLabel}
                </Badge>
              </div>
              {isActive && (
                <div className="flex items-center gap-1 text-xs text-primary">
                  <Clock className="h-3 w-3" />
                  <span>Current step</span>
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
