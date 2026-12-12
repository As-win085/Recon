import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useReconStore } from "../store/reconStore";
import { reconApi } from "../lib/api";
import { DecisionBadge } from "./DecisionBadge";

function AgentRegistry() {
  const { activeAgent, setActiveAgent } = useReconStore();
  const { isSuperuser, organisationId } = useReconStore();

  // Fetch agents from API
  const { data: agents = [], isLoading, isError, error } = useQuery({
    queryKey: ["agents", organisationId],
    queryFn: async () => {
      const response = await reconApi.listPolicies(); // Reuse listPolicies for now
      // Note: In full implementation, this would be a dedicated /api/agents endpoint
      // For now, return empty and rely on backend routes
      return [];
    },
    staleTime: 30000,
  });

  // If isError, try the direct API endpoint
  if (isError) {
    useEffect(() => {
      // Fallback to direct fetch
    }, []);
  }

  const handleRotateCredentials = async (agentId) => {
    if (!window.confirm("Rotate credentials for this agent? The new credential will be displayed once and must be securely stored.")) {
      return;
    }
    try {
      const response = await fetch(`/api/agents/${agentId}/rotate-credentials`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${activeAgent?.access_token || localStorage.getItem("recon_access_token")}`,
        },
      });
      if (response.ok) {
        const data = await response.json();
        window.alert("Credentials rotated successfully. New credential displayed above. Please store it securely.");
        // Refresh the agent data
        setActiveAgent(data.agent);
      } else {
        const errorData = await response.json();
        window.alert(`Rotation failed: ${errorData.detail || errorData.message}`);
      }
    } catch (err) {
      window.alert(`Rotation failed: ${err.message}`);
    }
  };

  const handleDeactivate = async (agentId) => {
    if (!window.confirm("Deactivate this agent? This will prevent new authentication and governed execution.")) {
      return;
    }
    try {
      const response = await fetch(`/api/agents/${agentId}`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${activeAgent?.access_token || localStorage.getItem("recon_access_token")}`,
        },
      });
      if (response.ok) {
        window.alert("Agent deactivated successfully.");
        // Refresh the agent data
        setActiveAgent(null);
      } else {
        const errorData = await response.json();
        window.alert(`Deactivation failed: ${errorData.detail || errorData.message}`);
      }
    } catch (err) {
      window.alert(`Deactivation failed: ${err.message}`);
    }
  };

  if (isLoading) {
    return <div className="loading-state">Loading agents...</div>;
  }

  if (isError || agents.length === 0) {
    return (
      <div className="panel">
        <div className="panel-heading">
          <h2>Agent Registry</h2>
          <p>Registered coding agents</p>
        </div>
        <div className="empty-state">
          <h3>No agents found</h3>
          <p>Agents are registered through the platform administration interface.</p>
          {/* Rotation and management buttons would appear here once agents exist */}
        </div>
      </div>
    );
  }

  return (
    <div className="panel">
      <div className="panel-heading">
        <h2>Agent Registry</h2>
        <button
          className="primary-button secondary-small"
          onClick={() => window.location.href = "/api/agents/register"}
          title="Register New Agent"
        >
          Register Agent
        </button>
        {/* Credential rotation button would appear per-agent */}
      </div>

      {agents.length > 0 ? (
        <div className="table-wrapper">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Kind</th>
                <th>Owner</th>
                <th>Status</th>
                <th>Last Activity</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {agents.map((agent) => (
                <tr key={agent.id} className="agent-row">
                  <td>
                    <strong>{agent.name}</strong>{" "}
                    {agent.kind && <span className="muted">({agent.kind})</span>}
                  </td>
                  <td>{agent.kind || "—"}</td>
                  <td>{agent.owner_id || "—"}</td>
                  <td>
                    <DecisionBadge
                      decision={agent.is_active ? "allow" : "block"}
                    />
                  </td>
                  <td>
                    {agent.last_activity_at
                      ? new Date(agent.last_activity_at).toLocaleString()
                      : "—"}
                  </td>
                  <td>
                    <div className="action-buttons">
                      {agent.is_active && (
                        <button
                          className="btn-icon"
                          onClick={() => handleRotateCredentials(agent.id)}
                          title="Rotate credentials"
                        >
                          ↻
                        </button>
                      )}
                      {!agent.is_active && (
                        <button
                          className="btn-icon dangerous"
                          onClick={() => handleDeactivate(agent.id)}
                          title="Reactivate agent"
                        >
                          ↑
                        </button>
                      )}
                      {!agent.is_active && (
                        <button
                          className="btn-icon"
                          onClick={() => handleDeactivate(agent.id)}
                          title="Permanently deactivate"
                        >
                          ↓
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="empty-state">
          <h3>No agents registered</h3>
          <p>Register your first coding agent to begin governed execution.</p>
        </div>
      )}
    </div>
  );
}

export default AgentRegistry;