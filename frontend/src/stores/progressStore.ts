import { create } from "zustand";
import type { AssignmentStage, EscalationAlert } from "@/types";

type StageStatus = "waiting" | "running" | "complete" | "failed" | "escalated";

interface ProgressState {
  // stages[assignmentId][stageName] = status
  stages: Record<string, Record<string, StageStatus>>;
  escalation: EscalationAlert | null;
  setStage: (assignmentId: string, stageName: string, status: StageStatus) => void;
  initStages: (assignmentId: string, stages: AssignmentStage[]) => void;
  setEscalation: (alert: EscalationAlert | null) => void;
  clearAssignment: (assignmentId: string) => void;
}

export const useProgressStore = create<ProgressState>((set) => ({
  stages: {},
  escalation: null,

  setStage: (assignmentId, stageName, status) =>
    set((state) => ({
      stages: {
        ...state.stages,
        [assignmentId]: {
          ...(state.stages[assignmentId] ?? {}),
          [stageName]: status,
        },
      },
    })),

  initStages: (assignmentId, stages) =>
    set((state) => {
      const stageMap: Record<string, StageStatus> = {};
      for (const s of stages) {
        stageMap[s.stage_name] = s.status as StageStatus;
      }
      return {
        stages: { ...state.stages, [assignmentId]: stageMap },
      };
    }),

  setEscalation: (alert) => set({ escalation: alert }),

  clearAssignment: (assignmentId) =>
    set((state) => {
      const { [assignmentId]: _, ...rest } = state.stages;
      return { stages: rest };
    }),
}));
