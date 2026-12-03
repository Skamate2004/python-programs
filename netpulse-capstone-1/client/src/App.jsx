import { useEffect, useState } from "react";
import {
  Activity,
  Boxes,
  CircleAlert,
  LoaderCircle,
  Network,
  RefreshCw,
  Router,
  Server,
  WifiOff,
} from "lucide-react";
import "./App.css";

const typeIcons = {
  router: Router,
  switch: Network,
  server: Server,
};

function App() {
  const [devices, setDevices] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    async function loadDevices() {
      setIsLoading(true);
      setError(null);
      try {
        const response = await fetch("/devices", { signal: controller.signal });
        if (!response.ok) {
          throw new Error(`The device service returned HTTP ${response.status}.`);
        }

        const result = await response.json();
        if (!Array.isArray(result)) {
          throw new Error("The device service returned an unexpected response.");
        }
        setDevices(result);
      } catch (requestError) {
        if (controller.signal.aborted) return;
        setError(
          requestError instanceof Error
            ? requestError.message
            : "The device inventory could not be loaded.",
        );
      } finally {
        if (!controller.signal.aborted) setIsLoading(false);
      }
    }

    void loadDevices();
    return () => controller.abort();
  }, [refreshKey]);

  const onlineCount = devices?.filter((device) => device.status === "online").length ?? 0;
  const offlineCount = devices?.filter((device) => device.status === "offline").length ?? 0;
  const metrics = [
    {
      label: "Total devices",
      value: devices?.length ?? 0,
      detail: "In your inventory",
      tone: "total",
      Icon: Boxes,
    },
    {
      label: "Online devices",
      value: onlineCount,
      detail: "Reporting normally",
      tone: "online",
      Icon: Activity,
    },
    {
      label: "Offline devices",
      value: offlineCount,
      detail: "Need attention",
      tone: "offline",
      Icon: WifiOff,
    },
  ];

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <a className="brand" href="/" aria-label="NetPulse dashboard home">
            <span className="brand-mark" aria-hidden="true">
              <Activity size={21} strokeWidth={2.2} />
            </span>
            <span className="brand-copy">
              <span className="brand-name">NetPulse</span>
              <span className="brand-caption">Network operations</span>
            </span>
          </a>
          <div className="connection-state" aria-live="polite">
            <span className={`connection-dot${error ? " is-error" : ""}`} />
            {error ? "API unavailable" : isLoading ? "Syncing inventory" : "API connected"}
          </div>
        </div>
      </header>

      <main className="dashboard">
        <section className="page-heading" aria-labelledby="page-title">
          <div>
            <p className="eyebrow">Network overview</p>
            <h1 id="page-title">Device inventory</h1>
            <p className="page-description">A clear view of every device on your network.</p>
          </div>
          <button
            className="refresh-button"
            type="button"
            onClick={() => setRefreshKey((key) => key + 1)}
            disabled={isLoading}
            aria-label="Refresh device inventory"
            title="Refresh inventory"
          >
            <RefreshCw size={17} className={isLoading ? "is-spinning" : ""} />
            <span>Refresh</span>
          </button>
        </section>

        <section className="metrics" aria-label="Device status summary">
          {metrics.map(({ label, value, detail, tone, Icon }) => (
            <article className={`metric metric-${tone}`} key={label}>
              <div className="metric-topline">
                <span className="metric-label">{label}</span>
                <span className="metric-icon" aria-hidden="true">
                  <Icon size={18} strokeWidth={2} />
                </span>
              </div>
              <div className="metric-bottomline">
                <strong className="metric-value">{value}</strong>
                <span className="metric-detail">{detail}</span>
              </div>
            </article>
          ))}
        </section>

        <section className="inventory-panel" aria-labelledby="inventory-title">
          <div className="inventory-heading">
            <div className="inventory-title-group">
              <span className="section-icon" aria-hidden="true">
                <Network size={17} />
              </span>
              <div>
                <p className="eyebrow">Live from SQLite</p>
                <h2 id="inventory-title">All devices</h2>
              </div>
            </div>
            <span className="device-count">
              {devices?.length ?? 0} {devices?.length === 1 ? "device" : "devices"}
            </span>
          </div>

          {error && (
            <div className="state-panel error-panel" role="alert">
              <span className="state-icon error-icon" aria-hidden="true">
                <CircleAlert size={20} />
              </span>
              <div>
                <h3>Inventory could not be loaded</h3>
                <p>{error} Check that the FastAPI server is running, then retry.</p>
              </div>
              <button
                className="retry-button"
                type="button"
                onClick={() => setRefreshKey((key) => key + 1)}
              >
                Try again
              </button>
            </div>
          )}

          {!error && isLoading && (
            <div className="state-panel loading-panel" role="status" aria-live="polite">
              <LoaderCircle className="loading-spinner" size={22} />
              <span>Loading device inventory...</span>
            </div>
          )}

          {!error && !isLoading && devices?.length === 0 && (
            <div className="state-panel empty-panel" role="status">
              <span className="state-icon empty-icon" aria-hidden="true">
                <Boxes size={21} />
              </span>
              <div>
                <h3>No devices yet</h3>
                <p>Your device inventory is empty.</p>
              </div>
            </div>
          )}

          {!error && !isLoading && devices && devices.length > 0 && (
            <div className="table-scroll">
              <table className="device-table">
                <caption className="visually-hidden">Network device inventory</caption>
                <thead>
                  <tr>
                    <th scope="col">Device ID</th>
                    <th scope="col">Device name</th>
                    <th scope="col">Type</th>
                    <th scope="col">IP address</th>
                    <th scope="col">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {devices.map((device) => {
                    const TypeIcon = typeIcons[device.device_type] ?? Network;
                    return (
                      <tr key={device.device_id}>
                        <td className="device-id">{device.device_id}</td>
                        <td className="device-name">{device.name}</td>
                        <td>
                          <span className="type-label">
                            <TypeIcon size={14} aria-hidden="true" />
                            {device.device_type}
                          </span>
                        </td>
                        <td className="ip-address">{device.ip_address}</td>
                        <td>
                          <span className={`status-label status-${device.status}`}>
                            <span className="status-dot" />
                            {device.status}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
          <div className="panel-footer">
            <span>Inventory records are served by the NetPulse API.</span>
            {!isLoading && !error && <span>Auto-refresh is off</span>}
          </div>
        </section>

        <footer className="page-footer">
          <span>NetPulse</span>
          <span>Network inventory dashboard</span>
        </footer>
      </main>
    </div>
  );
}

export default App;