import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  ChevronRight,
  ClipboardList,
  Clock3,
  FileText,
  LayoutDashboard,
  LoaderCircle,
  MessageSquare,
  RefreshCw,
  Search,
  Send,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  XCircle,
} from "lucide-react";

import { reconApi } from "./lib/api";
import {
  useAssistantChat,
  useAudit,
  useDocuments,
  useHealth,
  usePolicySearch,
} from "./hooks/useRecon";
import { useReconStore } from "./store/reconStore";

function DecisionBadge({ decision }) {
  const styles = {
    allow: "decision-allow",
    warn: "decision-warn",
    block: "decision-block",
    requires_approval: "decision-approval",
  };

  const labels = {
    allow: "Allowed",
    warn: "Warning",
    block: "Blocked",
    requires_approval: "Approval required",
  };

  const icons = {
    allow: <CheckCircle2 size={14} />,
    warn: <AlertTriangle size={14} />,
    block: <XCircle size={14} />,
    requires_approval: <ShieldAlert size={14} />,
  };

  return (
    <span className={`decision-badge ${styles[decision] || "decision-neutral"}`}>
      {icons[decision] || <Activity size={14} />}
      {labels[decision] || decision || "Unknown"}
    </span>
  );
}

function Sidebar({ activeTab, setActiveTab }) {
  const items = [
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "assistant", label: "AI Assistant", icon: MessageSquare },
    { id: "agents", label: "Agent Registry", icon: Shield },
    { id: "policies", label: "Policy Explorer", icon: BookOpen },
    { id: "policy-management", label: "Policy Management", icon: Shield },
    { id: "audit", label: "Audit History", icon: ClipboardList },
    { id: "executions", label: "Execution History", icon: History },
    { id: "approvals", label: "Approval Management", icon: ShieldAlert },
  ];

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark"><ShieldCheck size={22} /></div>
        <div>
          <div className="brand-name">recon<span>.</span></div>
          <div className="brand-caption">AI GOVERNANCE PLATFORM</div>
        </div>
      </div>

      <div className="workspace-label">WORKSPACE</div>
      <div className="workspace">
        <div className="workspace-avatar">N</div>
        <div className="workspace-info">
          <strong>Northwind</strong>
          <span>Engineering workspace</span>
        </div>
        <ChevronRight size={16} className="muted-icon" />
      </div>

      <div className="nav-label">MENU</div>
      <nav className="navigation">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              className={`nav-item ${activeTab === item.id ? "active" : ""}`}
              onClick={() => setActiveTab(item.id)}
            >
              <Icon size={18} />
              <span>{item.label}</span>
              {activeTab === item.id && <span className="nav-indicator" />}
            </button>
          );
        })}
      </nav>

      <div className="sidebar-bottom">
        <div className="sidebar-help">
          <div className="help-icon"><Sparkles size={17} /></div>
          <strong>Governance made clear.</strong>
          <p>Understand policy decisions with evidence, not guesswork.</p>
        </div>
        <div className="sidebar-footer">
          <span className="online-dot" /> Recon local environment
          <span className="version">v0.5</span>
        </div>
      </div>
    </aside>
  );
}

function Header({ title, subtitle }) {
  const health = useHealth();
  const connected = health.isSuccess;

  return (
    <header className="topbar">
      <div>
        <div className="breadcrumb">Northwind <ChevronRight size={13} /> {title}</div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>

      <div className="topbar-right">
        <div className={`connection-status ${connected ? "connected" : "disconnected"}`}>
          <span className="online-dot" />
          {health.isLoading ? "Checking API" : connected ? "API connected" : "API unavailable"}
        </div>
        <button
          className="icon-button"
          title="Refresh API status"
          onClick={() => health.refetch()}
        >
          <RefreshCw size={17} />
        </button>
        <div className="user-avatar" title="Demo user">D</div>
      </div>
    </header>
  );
}

function StatCard({ label, value, description, icon: Icon, tone }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span>{label}</span>
        <div className={`stat-icon ${tone}`}><Icon size={19} /></div>
      </div>
      <div className="stat-value">{value}</div>
      <div className="stat-description">{description}</div>
    </div>
  );
}

function EvidencePanel({ evaluation }) {
  if (!evaluation) {
    return (
      <section className="panel evidence-panel">
        <div className="panel-heading">
          <div>
            <h3>Decision evidence</h3>
            <p>Policy matches and evaluation reasons</p>
          </div>
          <Shield size={18} />
        </div>
        <div className="empty-state compact-empty">
          <div className="empty-icon"><BookOpen size={22} /></div>
          <strong>No evaluation selected</strong>
          <p>Submit a request to inspect its policy evidence here.</p>
        </div>
      </section>
    );
  }

  return (
    <section className="panel evidence-panel">
      <div className="panel-heading">
        <div>
          <h3>Decision evidence</h3>
          <p>Why Recon reached this decision</p>
        </div>
        <Shield size={18} />
      </div>

      <div className="evidence-decision">
        <span className="eyebrow">FINAL DECISION</span>
        <DecisionBadge decision={evaluation.decision} />
      </div>

      <div className="evidence-section">
        <div className="section-title">Detected intent</div>
        <div className="intent-grid">
          {Object.entries({
            Action: evaluation.intent?.action,
            Environment: evaluation.intent?.environment,
            Day: evaluation.intent?.deployment_day,
            Service: evaluation.intent?.service,
            "On-call approval": evaluation.intent?.on_call_approval,
            "Additional review": evaluation.intent?.additional_review_status,
          }).filter(([, value]) => value).map(([label, value]) => (
            <div className="intent-field" key={label}>
              <span>{label}</span>
              <strong>{String(value).replaceAll("_", " ")}</strong>
            </div>
          ))}
        </div>
      </div>

      <div className="evidence-section">
        <div className="section-title">
          Triggered reasons
          <span className="count-pill">{evaluation.reasons?.length || 0}</span>
        </div>
        {evaluation.reasons?.length ? (
          <div className="reason-list">
            {evaluation.reasons.map((reason, index) => (
              <div className="reason-item" key={`${reason.code}-${index}`}>
                <div className={`reason-marker ${reason.severity || "info"}`}>
                  {reason.severity === "critical"
                    ? <ShieldAlert size={15} />
                    : reason.severity === "warning"
                    ? <AlertTriangle size={15} />
                    : <CheckCircle2 size={15} />}
                </div>
                <div>
                  <strong>{reason.code?.replaceAll("_", " ")}</strong>
                  <p>{reason.message}</p>
                  {reason.policy_id && <span className="policy-ref">{reason.policy_id}</span>}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted-text">No reasons were returned.</p>
        )}
      </div>

      <div className="evidence-section">
        <div className="section-title">
          Retrieved policies
          <span className="count-pill">{evaluation.matched_policies?.length || 0}</span>
        </div>
        {evaluation.matched_policies?.length ? (
          <div className="policy-evidence-list">
            {evaluation.matched_policies.map((policy, index) => (
              <div className="policy-evidence" key={`${policy.chunk_id}-${index}`}>
                <div className="policy-evidence-top">
                  <span className="policy-ref">{policy.policy_id}</span>
                  <span className="similarity">
                    Similarity: {Number(policy.similarity).toFixed(3)}
                  </span>
                </div>
                <strong>{policy.title}</strong>
                <p>{policy.content}</p>
                <span className="source-path">
                  <FileText size={12} /> {policy.source_path}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted-text">No policy evidence was returned.</p>
        )}
      </div>
    </section>
  );
}

function ChatPanel({ compact = false }) {
  const [input, setInput] = useState("");
  const messages = useReconStore((state) => state.messages);
  const addMessage = useReconStore((state) => state.addMessage);
  const setLatestEvaluation = useReconStore((state) => state.setLatestEvaluation);
  const clearChat = useReconStore((state) => state.clearChat);
  const mutation = useAssistantChat();

  const suggestions = [
    "Can I deploy my billing fix to production this Friday?",
    "What approvals are required for a production release?",
    "What does Northwind's security policy say about sensitive data?",
  ];

  function submitMessage(event) {
    event.preventDefault();

    const message = input.trim();
    if (!message || mutation.isPending) return;

    addMessage({ role: "user", content: message });
    setInput("");

    mutation.mutate(message, {
      onSuccess: (result) => {
        setLatestEvaluation(result);
        addMessage({
          role: "assistant",
          content: result.answer,
          evaluation: result,
        });
      },
      onError: (error) => {
        addMessage({
          role: "assistant",
          content: `I couldn't complete the evaluation: ${error.message}`,
          isError: true,
        });
      },
    });
  }

  return (
    <section className={`panel chat-panel ${compact ? "chat-compact" : ""}`}>
      <div className="panel-heading chat-heading">
        <div className="assistant-title">
          <div className="assistant-icon"><Sparkles size={18} /></div>
          <div>
            <h3>Ask Recon</h3>
            <p>Northwind policy and governance assistant</p>
          </div>
        </div>
        <button className="text-button" onClick={clearChat} title="Clear conversation">
          <Trash2 size={15} /> Clear
        </button>
      </div>

      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="chat-welcome">
            <div className="welcome-orb"><ShieldCheck size={27} /></div>
            <h2>Make confident decisions.</h2>
            <p>
              Ask about a deployment, policy or business action. Recon will evaluate
              it against Northwind's policies and show its evidence.
            </p>
            <div className="suggestion-list">
              <span className="eyebrow">TRY ASKING</span>
              {suggestions.map((suggestion) => (
                <button
                  key={suggestion}
                  className="suggestion"
                  onClick={() => setInput(suggestion)}
                >
                  {suggestion}
                  <ArrowUpRight size={14} />
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((message) => (
          <div className={`message-row ${message.role}`} key={message.id}>
            <div className={`message-avatar ${message.role}`}>
              {message.role === "assistant" ? <ShieldCheck size={16} /> : "D"}
            </div>
            <div className="message-body">
              <div className="message-meta">
                <strong>
                  {message.role === "assistant" ? "Recon" : "You"}
                </strong>
                <span>
                  {new Date(message.createdAt).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </span>
              </div>
              <div className={`message-bubble ${message.isError ? "message-error" : ""}`}>
                {message.content}
              </div>
              {message.evaluation && (
                <div className="message-result">
                  <DecisionBadge decision={message.evaluation.decision} />
                  <button
                    className="inline-link"
                    onClick={() => setLatestEvaluation(message.evaluation)}
                  >
                    Inspect evidence <ChevronRight size={13} />
                  </button>
                </div>
              )}
            </div>
          </div>
        ))}

        {mutation.isPending && (
          <div className="message-row assistant">
            <div className="message-avatar assistant"><ShieldCheck size={16} /></div>
            <div className="message-body">
              <div className="message-meta"><strong>Recon</strong></div>
              <div className="typing-indicator">
                <LoaderCircle size={15} className="spin" />
                Checking policies and evaluating request...
              </div>
            </div>
          </div>
        )}
      </div>

      <form className="chat-composer" onSubmit={submitMessage}>
        <textarea
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="Ask Recon about a policy or planned action..."
          rows={2}
          maxLength={10000}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              event.currentTarget.form.requestSubmit();
            }
          }}
        />
        <div className="composer-footer">
          <span>Enter to send · Shift + Enter for a new line</span>
          <button
            type="submit"
            className="send-button"
            disabled={!input.trim() || mutation.isPending}
          >
            {mutation.isPending
              ? <LoaderCircle size={16} className="spin" />
              : <Send size={16} />}
            Evaluate
          </button>
        </div>
      </form>
    </section>
  );
}

function AuditPanel() {
  const audit = useAudit();

  if (audit.isLoading) return <LoadingState label="Loading audit history..." />;
  if (audit.isError)
    return <ErrorState message={audit.error.message} onRetry={audit.refetch} />;

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h3>Evaluation history</h3>
          <p>Previous Recon decisions and their audit identifiers</p>
        </div>
        <button className="icon-button" onClick={() => audit.refetch()} title="Refresh history">
          <RefreshCw size={16} />
        </button>
      </div>

      {!audit.data?.length ? (
        <EmptyState
          icon={ClipboardList}
          title="No evaluations yet"
          description="Requests evaluated by Recon will appear here."
        />
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Decision</th>
                <th>Actor</th>
                <th>Request ID</th>
                <th>Explanation</th>
                <th>Evaluated</th>
              </tr>
            </thead>
            <tbody>
              {audit.data.map((item) => (
                <tr key={item.id}>
                  <td>
                    <DecisionBadge decision={item.decision} />
                  </td>
                  <td>{item.actor || "—"}</td>
                  <td>
                    <code>{item.request_id.slice(0, 12)}...</code>
                  </td>
                  <td className="table-explanation">{item.explanation}</td>
                  <td>
                    {new Date(item.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function PolicyExplorer() {
  const [query, setQuery] = useState("");
  const search = usePolicySearch();
  const documents = useDocuments();

  function submit(event) {
    event.preventDefault();
    if (query.trim()) search.mutate(query.trim());
  }

  return (
    <div className="page-stack">
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h3>Search Northwind policies</h3>
            <p>
              Retrieve relevant policy passages from the Knowledge Engine
            </p>
          </div>
          <BookOpen size={19} />
        </div>

        <form className="policy-search-form" onSubmit={submit}>
          <div className="search-input-wrap">
            <Search size={17} />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="e.g. Friday production release approval"
            />
          </div>
          <button className="primary-button" disabled={!query.trim() || search.isPending}>
            {search.isPending
              ? <LoaderCircle size={16} className="spin" />
              : <Search size={16} />}
            Search policies
          </button>
        </form>

        {search.isError && (
          <div className="error-banner">{search.error.message}</div>
        )}

        {search.data && (
          <div className="search-results">
            <div className="section-title">
              {search.data.total_matches} matching passages
            </div>
            {search.data.matches.map((match, index) => (
              <div className="search-result" key={`${match.chunk_id}-${index}`}>
                <div className="policy-evidence-top">
                  <span className="policy-ref">{match.policy_id}</span>
                  <span className="similarity">
                    Similarity: {Number(match.similarity).toFixed(3)}
                  </span>
                </div>
                <h4>{match.title}</h4>
                <p>{match.content}</p>
                <span className="source-path">
                  <FileText size={12} /> {match.source_path}
                </span>
              </div>
            ))}
          </div>
        )}

        {documents.isLoading ? (
          <LoadingState label="Loading policy documents..." />
        ) : documents.isError ? (
          <ErrorState
            message={documents.error.message}
            onRetry={documents.refetch}
          />
        ) : documents.data?.length ? (
          <div className="document-list">
            {documents.data.map((document) => (
              <div className="document-item" key={document.id}>
                <div className="document-icon"><FileText size={18} /></div>
                <div className="document-info">
                  <strong>{document.title}</strong>
                  <span>
                    {document.policy_id} · {document.department} · v{document.version}
                  </span>
                </div>
                <span className="priority-label">
                  {document.priority}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon={BookOpen}
            title="No indexed documents"
            description="Ingest your Markdown policy documents through the Knowledge API."
          />
        )}
      </section>

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h3>Indexed policy documents</h3>
            <p>Documents currently stored in the Knowledge Engine</p>
          </div>
          <span className="count-pill">
            {documents.data?.length ?? "—"}
          </span>
        </div>
      </section>
    </div>
  );
}

function EmptyState({ icon: Icon, title, description }) {
  return (
    <div className="empty-state">
      <div className="empty-icon"><Icon size={23} /></div>
      <strong>{title}</strong>
      <p>{description}</p>
    </div>
  );
}

function LoadingState({ label }) {
  return (
    <div className="loading-state">
      <LoaderCircle className="spin" size={20} />
      {label}
    </div>
  );
}

function PolicyPolicyList({ policies, onEdit, onPublish }) {
  return (
    <div>
      <div className="section-title">Policies ({policies.length})</div>
      <PolicyPolicyGrid
        policies={policies}
        onEdit={onEdit}
        onPublish={onPublish}
      />
    </div>
  );
}

function PolicyPolicyGrid({ policies, onEdit, onPublish }) {
  return (
    <div className="policy-grid">
      {policies.map((policy) => (
        <div key={policy.id} className="policy-card">
          <div className="policy-header">
            <span className="policy-scope-badge">{policy.scope}</span>
            <h3>{policy.name}</h3>
            <span className="policy-status">{policy.status}</span>
          </div>
          <div className="policy-meta">
            <span>Key: {policy.policy_key}</span>
            {policy.organization_id && <span>Org: {policy.organization_id}</span>}
            {policy.workspace_id && <span>Workspace: {policy.workspace_id}</span>}
            {policy.repository_id && <span>Repo: {policy.repository_id}</span>}
          </div>
          <div className="policy-actions">
            {onEdit && <button onClick={() => onEdit(policy)}>Edit</button>}
            {onPublish && <button onClick={() => onPublish(policy)}>Publish</button>}
          </div>
        </div>
      ))}
    </div>
  );
}

function PolicyVersionHistory() {
  return (
    <div>
      <div className="section-title">Policy Version History</div>
      <p>Version lifecycle: draft → publish → supersede. Historical versions preserved for audit.</p>
    </div>
  );
}

function PolicyExceptionManager() {
  return (
    <div>
      <div className="section-title">Policy Exceptions</div>
      <p>Request, approve, reject and revoke exceptions. Approvals enforce separation of duties on the server.</p>
    </div>
  );
}

function PolicyCreateForm() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [policyKey, setPolicyKey] = useState("");
  const [scope, setScope] = useState("organisation");
  const [organizationId, setOrganizationId] = useState("");
  const [workspaceId, setWorkspaceId] = useState("");
  const [repositoryId, setRepositoryId] = useState("");
  const [error, setError] = useState(null);

  const handleCreate = async (event) => {
    event.preventDefault();
    if (!name.trim() || !policyKey.trim()) {
      setError("Policy name and key are required");
      return;
    }
    try {
      await reconApi.createPolicy({
        name,
        description: description || undefined,
        policy_key: policyKey,
        scope,
        organization_id: scope === "organisation" ? organizationId || undefined : undefined,
        workspace_id: scope === "workspace" ? workspaceId || undefined : undefined,
        repository_id: scope === "repository" ? repositoryId || undefined : undefined,
      });
      await queryClient.invalidateQueries({ queryKey: ["policies"] });
      setName("");
      setDescription("");
      setPolicyKey("");
      setScope("organisation");
      setOrganizationId("");
      setWorkspaceId("");
      setRepositoryId("");
      setError(null);
    } catch (err) {
      setError(err.message || "Failed to create policy");
    }
  };

  return (
    <form onSubmit={handleCreate} className="create-policy-form">
      <h3>Create New Policy</h3>
      <div className="form-group">
        <label>Policy Name</label>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. Production Release Policy"
          required
        />
      </div>
      <div className="form-group">
        <label>Policy Key</label>
        <input
          value={policyKey}
          onChange={(e) => setPolicyKey(e.target.value)}
          placeholder="e.g. NW-ENG-001"
          required
        />
      </div>
      <div className="form-group">
        <label>Scope</label>
        <select value={scope} onChange={(e) => setScope(e.target.value)}>
          <option value="platform">Platform</option>
          <option value="organisation">Organisation</option>
          <option value="workspace">Workspace</option>
          <option value="repository">Repository</option>
        </select>
      </div>
      {scope === "organisation" && (
        <div className="form-group">
          <label>Organisation ID</label>
          <input
            value={organizationId}
            onChange={(e) => setOrganizationId(e.target.value)}
            placeholder="Org UUID"
          />
        </div>
      )}
      {scope === "workspace" && (
        <div className="form-group">
          <label>Workspace ID</label>
          <input
            value={workspaceId}
            onChange={(e) => setWorkspaceId(e.target.value)}
            placeholder="Workspace UUID"
          />
        </div>
      )}
      {scope === "repository" && (
        <div className="form-group">
          <label>Repository ID</label>
          <input
            value={repositoryId}
            onChange={(e) => setRepositoryId(e.target.value)}
            placeholder="Repository UUID"
          />
        </div>
      )}
      <div className="form-group">
        <label>Description</label>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Policy description"
          rows={3}
        />
      </div>
      <button type="submit" className="primary-button">
        Create Policy
      </button>
      {error && <p className="error-message">{error}</p>}
    </form>
  );
}

function PolicyManagementPage() {
  const queryClient = useQueryClient();
  const [error, setError] = useState(null);
  const { data: policies, isLoading, isError, error: queryError, refetch } =
    useQuery({
      queryKey: ["policies"],
      queryFn: reconApi.listPolicies,
      staleTime: 30000,
    });

  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: ["policies"] });

  async function handleEdit(policy) {
    const content = window.prompt(
      `New draft content for "${policy.name}" (published version stays active):`,
    );
    if (content === null) return;
    try {
      setError(null);
      await reconApi.editPolicy(policy.id, { content });
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handlePublish(policy) {
    try {
      setError(null);
      const versions = await reconApi.listPolicyVersions(policy.id);
      const draft = versions.find((version) => version.status === "draft");
      if (!draft) {
        window.alert("No draft version is available to publish.");
        return;
      }
      const ok = window.confirm(
        `Publish version ${draft.version_number} of "${policy.name}"? ` +
          "It will supersede the currently published version.",
      );
      if (!ok) return;
      await reconApi.publishPolicy(policy.id, draft.version_number);
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  if (isLoading) return <LoadingState label="Loading policies..." />;
  if (isError) {
    return <ErrorState message={queryError.message} onRetry={refetch} />;
  }

  return (
    <div className="page-stack">
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Policy Management</h2>
            <p>Organisation-specific policy lifecycle</p>
          </div>
          <BookOpen size={19} />
        </div>

        {error && <div className="error-banner">{error}</div>}

        {!policies?.length ? (
          <EmptyState
            icon={BookOpen}
            title="No policies yet"
            description="Create your first policy to get started."
          />
        ) : (
          <div className="policy-management">
            <PolicyPolicyList
              policies={policies}
              onEdit={handleEdit}
              onPublish={handlePublish}
            />
            <PolicyVersionHistory />
            <PolicyExceptionManager />
          </div>
        )}

        <div className="panel">
          <div className="panel-heading">
            <div>
              <h3>Create New Policy</h3>
              <p>Start a new policy for your organisation.</p>
            </div>
          </div>
          <PolicyCreateForm />
        </div>
      </section>
    </div>
  );
}

function Overview({ auditData, documentsData, evaluation }) {
  const total = auditData?.length || 0;
  const count = (decision) =>
    auditData?.filter((item) => item.decision === decision).length || 0;

  return (
    <>
      <div className="welcome-row">
        <div>
          <div className="eyebrow">NORTHWIND GOVERNANCE</div>
          <h2>Decision intelligence, with evidence.</h2>
          <p>
            Monitor policy compliance, evaluate requests and understand every
            decision.
          </p>
        </div>
        <div className="date-chip">
          <Clock3 size={15} /> {new Date().toLocaleDateString()}
        </div>
      </div>

      <div className="stats-grid">
        <StatCard
          label="Evaluations"
          value={total}
          description="Recorded audit events"
          icon={Activity}
          tone="blue"
        />
        <StatCard
          label="Approval required"
          value={count("requires_approval")}
          description="Awaiting required approval"
          icon={ShieldAlert}
          tone="amber"
        />
        <StatCard
          label="Blocked"
          value={count("block")}
          description="Mandatory policy conflicts"
          icon={XCircle}
          tone="red"
        />
        <StatCard
          label="Indexed policies"
          value={documentsData?.length ?? "—"}
          description="Knowledge documents"
          icon={BookOpen}
          tone="green"
        />
      </div>

      <div className="overview-grid">
        <div className="overview-main">
          <ChatPanel compact />
        </div>
        <div className="overview-side">
          <EvidencePanel evaluation={evaluation} />
          <div className="panel quick-panel">
            <div className="panel-heading">
              <div>
                <h3>Decision distribution</h3>
                <p>Based on the latest 50 audit events</p>
              </div>
            </div>
            <Activity size={18} />
            {["allow", "warn", "requires_approval", "block"].map(
              (decision) => {
                const value = count(decision);
                const percentage = total ? (value / total) * 100 : 0;
                return (
                  <div className="distribution-row" key={decision}>
                    <div className="distribution-label">
                      <DecisionBadge decision={decision} />
                      <strong>{value}</strong>
                    </div>
                    <div className="distribution-track">
                      <div
                        className={`distribution-fill fill-${decision}`}
                        style={{ width: `${percentage}%` }}
                      />
                    </div>
                  </div>
                );
              }
            )}
          </div>
        </div>
      </div>
    </>
  );
}

export default function App() {
  const activeTab = useReconStore((state) => state.activeTab);
  const setActiveTab = useReconStore((state) => state.setActiveTab);
  const latestEvaluation = useReconStore((state) => state.latestEvaluation);

  const audit = useAudit();
  const documents = useDocuments();

  const pageInfo = {
    overview: [
      "Overview",
      "Your Northwind governance workspace at a glance.",
    ],
    assistant: [
      "AI Assistant",
      "Ask Recon to evaluate a request against Northwind policies.",
    ],
    agents: [
      "Agent Registry",
      "View and manage registered coding agents and credentials.",
    ],
    policies: [
      "Policy Explorer",
      "Search the indexed policy corpus used by the guardrails engine.",
    ],
    "policy-management": [
      "Policy Management",
      "Create, publish, and manage organisation-specific policies with version control, assignments and exceptions.",
    ],
    audit: ["Audit History", "Review recorded decisions and evaluation explanations."],
    executions: [
      "Execution History",
      "Governed execution state machine timeline and outcomes.",
    ],
    approvals: [
      "Approval Management",
      "View and manage pending execution approvals.",
    ],
    metrics: [
      "Metrics Dashboard",
      "Organisation-scoped execution metrics and decision distribution.",
    ],
  };

  const [title, subtitle] = pageInfo[activeTab] || pageInfo.overview;

  return (
    <div className="app-shell">
      <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} />

      <main className="main-area">
        <Header title={title} subtitle={subtitle} />

        <div className="page-content">
          {activeTab === "overview" && (
            <Overview
              auditData={audit.data}
              documentsData={documents.data}
              evaluation={latestEvaluation}
            />
          )}

          {activeTab === "assistant" && (
            <div className="assistant-layout">
              <ChatPanel />
              <EvidencePanel evaluation={latestEvaluation} />
            </div>
          )}

          {activeTab === "agents" && <AgentRegistry />}

          {activeTab === "policies" && <PolicyExplorer />}

{activeTab === "policy-management" && (
  <PolicyManagementPage />
)}

          {activeTab === "executions" && <ExecutionHistory />}

          {activeTab === "approvals" && <ApprovalManagement />}

          {activeTab === "audit" && <AuditPanel />}

          {activeTab === "metrics" && <MetricsDashboard />}
        </div>

        <footer className="app-footer">
          <span>Recon AI Governance</span>
          <span>Policy decisions are generated by deterministic guardrails.</span>
        </footer>
      </main>
    </div>
  );
}
