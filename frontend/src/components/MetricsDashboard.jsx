import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useReconStore } from "../store/reconStore";
import { reconApi } from "../lib/api";

function MetricsDashboard() {
  const { organisationId } = useReconStore();

  // Fetch execution statistics
  const { data: stats = {}, isLoading, isError, error } = useQuery({
    queryKey: ["execution-stats", organisationId],
    queryFn: async () => {
      try {
        const response = await fetch(
          `/api/executions/stats?organisation_id=${organisationId || ""}`,
          {
            headers: {
              Authorization: `Bearer ${localStorage.getItem("recon_access_token")}`,
            },
          }
        );
        if (response.ok) {
          const data = await response.json();
          return data || {};
        }
        return {};
      } catch (err) {
        console.error("Failed to fetch execution stats:", err);
        return {};
      }
    },
    staleTime: 60000,
  });

  // Fetch guardrails metrics
  const { data: gwMetrics = {}, isLoading: gwLoading, isError: gwError } = useQuery({
    queryKey: ["guardrails-metrics"],
    queryFn: async () => {
      try {
        const response = await fetch(
          `/api/guardrails/metrics`,
          {
            headers: {
              Authorization: `Bearer ${localStorage.getItem("recon_access_token")}`,
            },
          }
        );
        if (response.ok) {
          const data = await response.json();
          return data || {};
        }
        return {};
      } catch (err) {
        console.error("Failed to fetch guardrails metrics:", err);
        return {};
      }
    },
    staleTime: 60000,
  });

  if (isLoading && gwLoading) {
    return <div className="loading-state">Loading metrics...</div>;
  }

  if (isError) {
    return (
      <div className="panel">
        <div className="panel-heading">
          <h2>Metrics Dashboard</h2>
          <p>Error loading metrics</p>
        </div>
        <div className="error-banner">{error.message}</div>
      </div>
    );
  }

  return (
    <div className="panel">
      <div className="panel-heading">
        <h2>Metrics Dashboard</h2>
      </div>

      {/* Execution Statistics Section */}
      {Object.keys(stats).length > 0 && (
        <div style={{ marginBottom: "2rem" }}>
          <h3>Execution Statistics</h3>
          <div className="stats-grid">
            <div className="stat-card">
              <span className="stat-icon">📊</span>
              <div className="stat-value">{stats.total_executions || 0}</div>
              <div className="stat-description">Total executions</div>
            </div>
            <div className="stat-card">
              <span className="stat-icon">✅</span>
              <div className="stat-value">{stats.successful || 0}</div>
              <div className="stat-description">Successful</div>
            </div>
            <div className="stat-card">
              <span className="stat-icon">❌</span>
              <div className="stat-value">{stats.failed || 0}</div>
              <div className="stat-description">Failed</div>
            </div>
            <div className="stat-card">
              <span className="stat-icon">🚫</span>
              <div className="stat-value">{stats.blocked || 0}</div>
              <div className="stat-description">Blocked</div>
            </div>
            <div className="stat-card">
              <span className="stat-icon">⏳</span>
              <div className="stat-value">{stats.pending_approval || 0}</div>
              <div className="stat-description">Pending approval</div>
            </div>
            <div className="stat-card">
              <span className="stat-icon">⚠️</span>
              <div className="stat-value">{stats.interrupted || 0}</div>
              <div className="stat-description">Interrupted</div>
            </div>
          </div>
        </div>
      )}

      {/* Decision Distribution Section */}
      {gwMetrics.decision_distribution && Object.keys(gwMetrics.decision_distribution).length > 0 && (
        <div style={{ marginBottom: "2rem" }}>
          <h3>Decision Distribution</h3>
          <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap" }}>
            {Object.entries(gwMetrics.decision_distribution).map(
              ([decision, count]) => {
                const percentages = stats.total_executions
                  ? (count / stats.total_executions) * 100
                  : 0;
                const decisionLabels = {
                  allow: "Allowed",
                  warn: "Warning",
                  block: "Blocked",
                  requires_approval: "Approval required",
                };
                const decisionStyles = {
                  allow: "decision-allow",
                  warn: "decision-warn",
                  block: "decision-block",
                  requires_approval: "decision-approval",
                };

                return (
                  <div
                    key={decision}
                    style={{
                      flex: "1 1 100px",
                      minWidth: "100px",
                    }}
                  >
                    <span className={decisionStyles[decision] || "decision-neutral"}>
                      {decisionLabels[decision] || decision}
                    </span>
                    <span>{count} ({percentages.toFixed(1)}%)</span>
                  </div>
                );
              }
            )}
          </div>
        </div>
      )}

      {/* Agent Activity Section */}
      {gwMetrics.agent_activity && Object.keys(gwMetrics.agent_activity).length > 0 && (
        <div style={{ marginBottom: "2rem" }}>
          <h3>Agent Activity</h3>
          <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap" }}>
            {Object.entries(gwMetrics.agent_activity).map(
              ([agentId, activity]) => {
                return (
                  <div
                    key={agentId}
                    style={{
                      flex: "1 1 150px",
                      minWidth: "150px",
                      padding: "0.5rem",
                      background: "#f5f5f5",
                      borderRadius: "4px",
                    }}
                  >
                    <strong>Agent {agentId.slice(0, 8)}...</strong>
                    <span>
                      {activity.executions} execs, {activity.approvals} approvals
                    </span>
                  </div>
                );
              }
            )}
          </div>
        </div>
      )}

      {/* 24-hour Retention Section */}
      <div style={{ marginBottom: "2rem" }}>
        <h3>Result Retention</h3>
        <p>
          Execution results are retained for <strong>24 hours</strong> after
          execution completion. Beyond the retention window, result data is
          purged, but the uniqueness (idempotency key + fingerprint) record
          persists as a durable tombstone to prevent duplicate side effects.
        </p>
        <p>
          <em>This ensures idempotent retries are safe while preventing
          unbounded growth of execution records.</em>
        </p>
      </div>
    </div>
  );
}

export default MetricsDashboard;