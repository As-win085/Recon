import { create } from "zustand";
import { v4 as uuidv4 } from "uuid";

export const useReconStore = create((set) => ({
  activeTab: "overview",
  messages: [],
  latestEvaluation: null,

  setActiveTab: (activeTab) => set({ activeTab }),

  addMessage: (message) =>
    set((state) => ({
      messages: [
        ...state.messages,
        {
          id: uuidv4(),
          createdAt: new Date().toISOString(),
          ...message,
        },
      ],
    })),

  setLatestEvaluation: (latestEvaluation) =>
    set({ latestEvaluation }),

  clearChat: () =>
    set({
      messages: [],
      latestEvaluation: null,
    }),
}));
