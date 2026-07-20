"use client";
import { useEffect, useRef } from "react";
import { AssignmentProgressSocket } from "@/lib/websocket";
import { useProgressStore } from "@/stores/progressStore";
import type { ProgressEvent } from "@/types";

interface UseAssignmentProgressResult {
  stages: Record<string, string>;
  escalation: ReturnType<typeof useProgressStore>["escalation"];
  isConnected: boolean;
}

export function useAssignmentProgress(assignmentId: string): UseAssignmentProgressResult {
  const socketRef = useRef<AssignmentProgressSocket | null>(null);
  const connectedRef = useRef(false);
  const { stages, setStage, setEscalation, escalation } = useProgressStore();

  useEffect(() => {
    const socket = new AssignmentProgressSocket(assignmentId);
    socketRef.current = socket;

    const sub = socket.subscribe((event: ProgressEvent) => {
      connectedRef.current = true;
      if (event.type === "ping") return;

      setStage(assignmentId, event.stage_name, event.status as Parameters<typeof setStage>[2]);

      if (event.status === "escalated" && event.escalation_id) {
        setEscalation({
          escalation_id: event.escalation_id,
          stage_name: event.stage_name,
          company_name: event.company_name ?? null,
          timestamp: event.timestamp,
        });
      }
    });

    socket.connect();

    return () => {
      sub.unsubscribe();
      socket.disconnect();
    };
  }, [assignmentId, setStage, setEscalation]);

  const assignmentStages = stages[assignmentId] ?? {};

  return {
    stages: assignmentStages,
    escalation,
    isConnected: connectedRef.current,
  };
}
