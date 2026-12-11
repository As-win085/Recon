import {
  useMutation,
  useQuery,
} from "@tanstack/react-query";

import { reconApi } from "../lib/api";

export const reconKeys = {
  audit: ["recon", "audit"],
  documents: ["recon", "documents"],
  health: ["recon", "health"],
};

export function useHealth() {
  return useQuery({
    queryKey: reconKeys.health,
    queryFn: reconApi.health,
    retry: 1,
    refetchInterval: 30000,
  });
}

export function useAudit() {
  return useQuery({
    queryKey: reconKeys.audit,
    queryFn: () => reconApi.getAudit(50),
    staleTime: 10000,
  });
}

export function useDocuments() {
  return useQuery({
    queryKey: reconKeys.documents,
    queryFn: reconApi.getDocuments,
    staleTime: 30000,
  });
}

export function useAssistantChat() {
  return useMutation({
    mutationFn: (message) => reconApi.chat(message, "demo-user"),

    onSuccess: async () => {
      // Audit will be refetched by the component
    },
  });
}

export function usePolicySearch() {
  return useMutation({
    mutationFn: (query) => reconApi.searchPolicies(query, 8),
  });
}

export function usePolicyManagement() {
  return reconApi;
}
