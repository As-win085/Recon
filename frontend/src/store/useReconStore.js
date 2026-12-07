import { create } from "zustand";

export const useReconStore = create((set) => ({
  selectedSection: "overview",

  setSelectedSection: (section) =>
    set({ selectedSection: section }),

  selectedInteraction: null,

  setSelectedInteraction: (interaction) =>
    set({ selectedInteraction: interaction }),
}));