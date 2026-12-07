import { useQuery } from "@tanstack/react-query";
import {
  ShieldCheck,
  Server,
  Database,
  Activity,
} from "lucide-react";

const API_URL =
  import.meta.env.VITE_API_URL || "http://localhost:8000";

async function checkBackend() {
  const response = await fetch(`${API_URL}/health`);

  if (!response.ok) {
    throw new Error("Backend unavailable");
  }

  return response.json();
}

function App() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["backend-health"],
    queryFn: checkBackend,
    refetchInterval: 10000,
    retry: 1,
  });

  return (
    <main style={styles.container}>
      <header style={styles.header}>
        <div style={styles.brand}>
          <ShieldCheck size={30} />
          <div>
            <h1>RECON</h1>
            <p>AI Governance Platform</p>
          </div>
        </div>

        <span style={styles.badge}>
          DEVELOPMENT
        </span>
      </header>

      <section style={styles.hero}>
        <h2>Company-aware AI starts here.</h2>

        <p>
          Recon helps organisations ensure AI
          interactions align with their policies,
          goals and workflows.
        </p>
      </section>

      <section style={styles.grid}>
        <StatusCard
          icon={<Server />}
          title="Backend"
          value={
            isLoading
              ? "Checking..."
              : isError
                ? "Disconnected"
                : "Connected"
          }
          status={!isError && !isLoading}
        />

        <StatusCard
          icon={<Database />}
          title="Database"
          value="Verify via /ready"
          status={false}
        />

        <StatusCard
          icon={<Activity />}
          title="AI Engine"
          value="Not configured"
          status={false}
        />
      </section>

      <section style={styles.panel}>
        <h3>System overview</h3>

        <p>
          {data
            ? "Recon backend is responding successfully."
            : "Waiting for backend connection."}
        </p>

        <p>
          Backend: {API_URL}
        </p>

        <p>
          Health: {data?.status || "Unknown"}
        </p>
      </section>

      <footer style={styles.footer}>
        Recon · Northwind Prototype · v0.1.0
      </footer>
    </main>
  );
}

function StatusCard({ icon, title, value, status }) {
  return (
    <article style={styles.card}>
      <div style={styles.cardIcon}>{icon}</div>

      <p>{title}</p>

      <strong>{value}</strong>

      <small>
        {status ? "Operational" : "Not verified"}
      </small>
    </article>
  );
}

const styles = {
  container: {
    minHeight: "100vh",
    background: "#0b1120",
    color: "#e5e7eb",
    padding: "32px",
    fontFamily: "Inter, Arial, sans-serif",
  },
  header: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    maxWidth: "1100px",
    margin: "0 auto",
  },
  brand: {
    display: "flex",
    alignItems: "center",
    gap: "12px",
    color: "#60a5fa",
  },
  badge: {
    background: "#172554",
    color: "#93c5fd",
    padding: "8px 12px",
    borderRadius: "8px",
    fontSize: "12px",
  },
  hero: {
    maxWidth: "1100px",
    margin: "90px auto 40px",
  },
  grid: {
    maxWidth: "1100px",
    margin: "0 auto",
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
    gap: "20px",
  },
  card: {
    background: "#111c30",
    border: "1px solid #26344a",
    borderRadius: "12px",
    padding: "24px",
  },
  cardIcon: {
    color: "#60a5fa",
  },
  panel: {
    maxWidth: "1100px",
    margin: "30px auto",
    padding: "25px",
    background: "#111c30",
    border: "1px solid #26344a",
    borderRadius: "12px",
  },
  footer: {
    maxWidth: "1100px",
    margin: "80px auto 0",
    color: "#64748b",
    fontSize: "13px",
  },
};

export default App;