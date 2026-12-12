import React, { useEffect, useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { useReconStore } from "../store/reconStore";
import { reconApi } from "../lib/api";
import { DecisionBadge } from "./DecisionBadge";

function ApprovalManagement() {
  const { activeAgent, organisationId } = useReconStore();

  // Fetch pending approvals
  const { data: pendingApprovals = [], isLoading, isError, error } = useQuery({
    queryKey: ["pending-approvals", organisationId],
    queryFn: async () => {
      try {
        const response = await fetch(
          `/api/executions/pending-approval?organisation_id=${organisationId || ""}`,
          {
            headers: {
              Authorization: `Bearer ${activeAgent?.access_token || localStorage.getItem("recon_access_token")}`,
            },
          }
        );
        if (response.ok) {
          const data = await response.json();
          return data.approvals || data || [];
        }
        return [];
      } catch (err) {
        console.error("Failed to fetch pending approvals:", err);
        return [];
      }
    },
    staleTime: 30000,
  });

  // Approve mutation
  const approveMutation = useMutation({
    mutationFn: async (executionId) => {
      const response = await fetch(
        `/api/executions/${executionId}/approve`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${activeAgent?.access_token || localStorage.getItem("recon_access_token")}`,
          },
        }
      );
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || data.message || "Approval failed");
      }
      return response.json();
    },
    onSuccess: () => {
      // Refetch approvals
      approveMutation.refetch();
    },
  });

  // Reject mutation
  const rejectMutation = useMutation({
    mutationFn: async (executionId) => {
      const response = await fetch(
        `/api/executions/${executionId}/reject`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${activeAgent?.access_token || localStorage.getItem("recon_access_token")}`,
          },
        }
      );
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || data.message || "Rejection failed");
      }
      return response.json();
    },
    onSuccess: () => {
      // Refetch approvals
      rejectMutation.refetch();
    },
  });

  if (isLoading) {
    return <div className="loading-state">Loading pending approvals...</div>;
  }

  if (isError) {
    return (
      <div className="panel">
        <div className="panel-heading">
          <h2>Approval Management</h2>
          <p>Error loading approvals</p>
        </div>
        <div className="error-banner">{error.message}</div>
      </div>
    );
  }

  if (pendingApprovals.length === 0) {
    return (
      <div className="panel">
        <div className="panel-heading">
          <h2>Approval Management</h2>
          <p>No pending approvals</p>
        </div>
        <div className="empty-state">
          <h3>No pending approvals</h3>
          <p>
            All execution requests are either approved, blocked, or do not
            require approval. Use the AI Assistant to submit new requests.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="panel">
      <div className="panel-heading">
        <h2>Approval Management</h2>
        <span className="muted-text">
          {pendingApprovals.length} pending approval{"s"[pendingApprovals.length !== 1]}
        </span>
      </div>

      <div className="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>Execution ID</th>
              <th>Operation</th>
              <th>Resource</th>
              <th>Agent</th>
              <th>Requested</th>
              <th>Decision</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {pendingApprovals.map((approval) => (
              <tr key={approval.id} className="approval-row">
                <td>
                  <code>{approval.id.slice(0, 12)}...</code>
                </td>
                <td>
                  {approval.operation || "—"}
                </td>
                <td>
                  {approval.resource_identifier || "—"}
                </td>
                <td>
                  {approval.agent_id ? (
                    <code>{approval.agent_id.slice(0, 8)}...</code>
                  ) : "—"}
                </td>
                <td>
                  {new Date(approval.requested_at).toLocaleString()}
                </td>
                <td>
                  <DecisionBadge
                    decision={approval.decision}
                  />
                  <span className="muted">
                    {stateLabels[approval.status] || approval.status}
                  </span>
                </td>
                <td>
                  <div className="action-buttons">
                    {approval.status === "pending_approval" && (
                      <button
                        className="btn-icon primary"
                        onClick={() => {
                          approveMutation.mutate(approval.id);
                        }}
                        title="Approve"
                      >
                        ✓ Approve
                      </button>
                    )}
                    {approval.status === "pending_approval" && (
                      <button
                        className="btn-icon dangerous"
                        onClick={() => {
                          rejectMutation.mutate(approval.id);
                        }}
                        title="Reject"
                      >
                        ✗ Reject
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="panel" style={{ marginTop: "1.5rem" }}>
        <div className="panel-heading" style={{ padding: "0.5rem 1rem" }}>
          <h3>Approval Workflow</h3>
        </div>
        <div style={{ fontSize: "0.85rem", lineHeight: 1.6 }}>
          <p>
            <strong>Pending Approval</strong>: Execution requires human approval
            before authorization can be granted. The authorization token is held
            until approval is granted or rejected.
          </p>
          <p>
            <strong>Approved</strong>: Authorization granted. Execution can
            proceed through the controlled gateway.
          </p>
          <p>
            <strong>Rejected</strong>: Authorization denied. Execution cannot
            proceed. The execution request may be cancelled or resubmitted.
          </p>
          <br />
          <strong>Only the agent owner or platform admin can approve/reject.</strong>
        </div>
      </div>
    </div>
  );
}

export default ApprovalManagement;