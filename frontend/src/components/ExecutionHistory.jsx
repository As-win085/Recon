import React, { useEffect, useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { useReconStore } from "../store/reconStore";
import { reconApi } from "../lib/api";
import { DecisionBadge } from "./DecisionBadge";

function ExecutionHistory() {
  const { organisationId, activeAgent } = useReconStore();

  // Fetch executions from API
  const { data: executions = [], isLoading, isError, error } = useQuery({
    queryKey: ["executions", organisationId],
    queryFn: async () => {
      try {
        const response = await fetch(
          `/api/executions?organisation_id=${organisationId || ""}`,
          {
            headers: {
              Authorization: `Bearer ${activeAgent?.access_token || localStorage.getItem("recon_access_token")}`,
            },
          }
        );
        if (response.ok) {
          const data = await response.json();
          return data.executions || data || [];
        }
        return [];
      } catch (err) {
        console.error("Failed to fetch executions:", err);
        return [];
      }
    },
    staleTime: 30000,
  });

  // State machine labels
  const stateLabels = {
    requested: "Requested",
    authorized: "Authorized",
    executing: "Executing",
    succeeded: "Succeeded",
    failed: "Failed",
    interrupted: "Interrupted",
    reconciliation: "Reconciliation",
    reconciled: "Reconciled",
    blocked: "Blocked",
    pending_approval: "Pending Approval",
    expired: "Expired",
    cancelled: "Cancelled",
  };

  const stateColors = {
    requested: "gray",
    authorized: "blue",
    executing: "blue",
    succeeded: "green",
    failed: "red",
    interrupted: "orange",
    reconciliation: "yellow",
    reconciled: "purple",
    blocked: "red",
    pending_approval: "amber",
    expired: "gray",
    cancelled: "gray",
  };

  const stateOrder = {
    requested: 1,
    authorized: 2,
    executing: 3,
    succeeded: 4,
    failed: 4,
    interrupted: 5,
    reconciliation: 6,
    reconciled: 7,
    blocked: 99, // terminal
    pending_approval: 3,
    expired: 99, // terminal
    cancelled: 99, // terminal
  };

  if (isLoading) {
    return <div className="loading-state">Loading execution history...</div>;
  }

  if (isError) {
    return (
      <div className="panel">
        <div className="panel-heading">
          <h2>Execution History</h2>
          <p>Error loading executions</p>
        </div>
        <div className="error-banner">{error.message}</div>
      </div>
    );
  }

  // Group executions by status for the timeline
  const sortedExecutions = [...executions].sort(
    (a, b) => new Date(b.requested_at) - new Date(a.requested_at)
  );

  if (sortedExecutions.length === 0) {
    return (
      <div className="panel">
        <div className="panel-heading">
          <h2>Execution History</h2>
          <p>No executions found</p>
        </div>
        <div className="empty-state">
          <h3>No executions recorded</h3>
          <p>
            Executed actions will appear here. Use the AI Assistant to request
            a governed action, or create an execution through the API.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="panel">
      <div className="panel-heading">
        <h2>Execution History</h2>
        <p>Governed execution state machine timeline</p>
        <span className="muted-text">
          {sortedExecutions.length} execution{"s"[sortedExecutions.length !== 1]}
        </span>
      </div>

      <div className="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Operation</th>
              <th>Resource</th>
              <th>Status</th>
              <th>Agent</th>
              <th>Timestamps</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {sortedExecutions.map((exec) => (
              <tr key={exec.id} className="execution-row">
                <td>
                  <code>{exec.id.slice(0, 12)}...</code>
                </td>
                <td>
                  {exec.operation || "—"}
                </td>
                <td>
                  {exec.resource_identifier || "—"}
                </td>
                <td>
                  <DecisionBadge
                    decision={exec.status === "succeeded" ? "allow" : exec.status === "failed" ? "block" : exec.status === "requires_approval" ? "requires_approval" : exec.status}
                  />
                  <span className="muted">{stateLabels[exec.status] || exec.status}</span>
                </td>
                <td>
                  {exec.agent_id ? (
                    <code>{exec.agent_id.slice(0, 8)}...</code>
                  ) : "—"}
                </td>
                <td>
                  <div className="timestamps">
                    <span>{new Date(exec.requested_at).toLocaleString()}</span>
                    {exec.started_at && (
                      <span>/ {new Date(exec.started_at).toLocaleString()}</span>
                    )}
                    {exec.completed_at && (
                      <span>/ {new Date(exec.completed_at).toLocaleString()}</span>
                    )}
                  </div>
                </td>
                <td>
                  <div className="action-buttons">
                    {exec.status === "pending_approval" && (
                      <button
                        className="btn-icon"
                        onClick={() =>
                          window.confirm("Approve this execution?") && fetch(
                            `/api/executions/${exec.id}/approve`,
                            {
                              method: "POST",
                              headers: {
                                Authorization: `Bearer ${activeAgent?.access_token || localStorage.getItem("recon_access_token")}`,
                              },
                            }
                          )
                        }
                        title="Approve"
                      >
                        ✓
                      </button>
                    )}
                    {exec.status === "pending_approval" && (
                      <button
                        className="btn-icon dangerous"
                        onClick={() =>
                          window.confirm("Reject this execution?") && fetch(
                            `/api/executions/${exec.id}/reject`,
                            {
                              method: "POST",
                              headers: {
                                Authorization: `Bearer ${activeAgent?.access_token || localStorage.getItem("recon_access_token")}`,
                              },
                            }
                          )
                        }
                        title="Reject"
                      >
                        ✗
                      </button>
                    )}
                    {exec.status === "executing" && (
                      <button
                        className="btn-icon"
                        title="View details"
                      >
                        📋
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* State machine explanation below the table */}
      <div className="panel" style={{ marginTop: "1.5rem" }}>
        <div className="panel-heading" style={{ padding: "0.5rem 1rem" }}>
          <h3>Execution State Machine</h3>
        </div>
        <div style={{ fontSize: "0.85rem", lineHeight: 1.6 }}>
          <div>
            <strong>REQUESTED</strong> → {" "}
            <strong>AUTHORIZED</strong> → {" "}
            <strong>EXECUTING</strong> → {" "}
            <strong>SUCCEEDED/FAILED/INTERRUPTED</strong> → {" "}
            <strong>RECONCILIATION</strong> → {" "}
            <strong>RECONCILED</strong> (terminal)
          </div>
          <br />
          <strong>BLOCKED</strong> and <strong>EXPIRED</strong> and <strong>CANCELLED</strong> are terminal states.
          <br />
          <strong>RECONCILED</strong> does NOT mean the action is safe to retry.
        </div>
      </div>
    </div>
  );
}

export default ExecutionHistory;