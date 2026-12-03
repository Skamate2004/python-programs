import { useEffect, useState } from "react";
import {
  Activity,
  Bell,
  BarChart3,
  Boxes,
  CheckCircle2,
  CircleAlert,
  LoaderCircle,
  Network,
  Plus,
  RefreshCw,
  Router,
  Search,
  Server,
  WifiOff,
  X,
} from "lucide-react";
import "./App.css";

/** @typedef {{ device_type: "router" | "switch" | "server", total: number, online: number, offline: number }} DeviceTypeAnalytics */
/** @typedef {{ device_id: string, device_name: string, alert_count: number }} DeviceAlertCount */
/** @typedef {{ id: number, device_id: string, device_name: string, message: string, timestamp: string }} LatestAlert */
/** @typedef {{ total_devices: number, online_devices: number, offline_devices: number, device_types: DeviceTypeAnalytics[], total_alerts: number, alert_counts_by_device: DeviceAlertCount[], repeated_alert_devices: DeviceAlertCount[], latest_alerts: LatestAlert[] }} DeviceAnalytics */

const typeIcons = {
  router: Router,
  switch: Network,
  server: Server,
};

function isDeviceAnalytics(value) {
  return value !== null
    && typeof value === "object"
    && typeof value.total_devices === "number"
    && typeof value.online_devices === "number"
    && typeof value.offline_devices === "number"
    && typeof value.total_alerts === "number"
    && Array.isArray(value.device_types)
    && Array.isArray(value.alert_counts_by_device)
    && Array.isArray(value.repeated_alert_devices)
    && Array.isArray(value.latest_alerts);
}

function App() {
  const [devices, setDevices] = useState(null);
  const [allDevices, setAllDevices] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState(null);
  const [successMessage, setSuccessMessage] = useState("");
  const [analytics, setAnalytics] = useState(/** @type {DeviceAnalytics | null} */ (null));
  const [analyticsLoading, setAnalyticsLoading] = useState(true);
  const [analyticsError, setAnalyticsError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadDevices() {
      setIsLoading(true);
      setError(null);
      try {
        const parameters = new URLSearchParams();
        if (search.trim()) parameters.set("search", search.trim());
        if (statusFilter) parameters.set("status", statusFilter);
        if (typeFilter) parameters.set("device_type", typeFilter);
        const filteredPath = parameters.size ? `/devices?${parameters}` : "/devices";
        const inventoryResponse = await fetch("/devices", { signal: controller.signal });
        const filteredResponse = filteredPath === "/devices"
          ? inventoryResponse
          : await fetch(filteredPath, { signal: controller.signal });
        if (!inventoryResponse.ok || !filteredResponse.ok) {
          const failedResponse = !inventoryResponse.ok ? inventoryResponse : filteredResponse;
          throw new Error(`The device service returned HTTP ${failedResponse.status}.`);
        }

        const inventory = await inventoryResponse.json();
        const result = filteredResponse === inventoryResponse
          ? inventory
          : await filteredResponse.json();
        if (!Array.isArray(inventory) || !Array.isArray(result)) {
          throw new Error("The device service returned an unexpected response.");
        }
        setAllDevices(inventory);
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
  }, [refreshKey, search, statusFilter, typeFilter]);

  useEffect(() => {
    const controller = new AbortController();

    async function loadAnalytics() {
      setAnalyticsLoading(true);
      setAnalyticsError(null);
      try {
        const response = await fetch("/analytics/devices", { signal: controller.signal });
        if (!response.ok) {
          throw new Error(`Analytics service returned HTTP ${response.status}.`);
        }
        const result = await response.json();
        if (!isDeviceAnalytics(result)) {
          throw new Error("The analytics service returned an unexpected response.");
        }
        setAnalytics(result);
      } catch (requestError) {
        if (controller.signal.aborted) return;
        setAnalyticsError(
          requestError instanceof Error
            ? requestError.message
            : "Device analytics could not be loaded.",
        );
      } finally {
        if (!controller.signal.aborted) setAnalyticsLoading(false);
      }
    }

    void loadAnalytics();
    return () => controller.abort();
  }, [refreshKey]);

  const onlineCount = allDevices?.filter((device) => device.status === "online").length ?? 0;
  const offlineCount = allDevices?.filter((device) => device.status === "offline").length ?? 0;
  const metrics = [
    {
      label: "Total devices",
      value: allDevices?.length ?? 0,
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

  async function handleSubmit(event) {
    event.preventDefault();
    setIsSubmitting(true);
    setFormError(null);
    setSuccessMessage("");

    const formData = new FormData(event.currentTarget);
    const payload = {
      name: formData.get("name").trim(),
      device_type: formData.get("device_type"),
      ip_address: formData.get("ip_address").trim(),
    };

    try {
      const response = await fetch("/devices", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        const problem = await response.json().catch(() => null);
        const detail = Array.isArray(problem?.detail)
          ? problem.detail.map((issue) => issue.msg).join(" ")
          : problem?.detail;
        throw new Error(detail || `Registration failed with HTTP ${response.status}.`);
      }

      const created = await response.json();
      setIsFormOpen(false);
      setSuccessMessage(`${created.name} was added to the inventory.`);
      setRefreshKey((key) => key + 1);
    } catch (requestError) {
      setFormError(
        requestError instanceof Error
          ? requestError.message
          : "The device could not be registered. Check the API connection and try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  function clearFilters() {
    setSearch("");
    setStatusFilter("");
    setTypeFilter("");
  }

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
          <button
            className="add-device-button"
            type="button"
            onClick={() => {
              setFormError(null);
              setIsFormOpen(true);
            }}
          >
            <Plus size={17} />
            <span>Add Device</span>
          </button>
        </section>

        {successMessage && (
          <div className="success-message" role="status">
            <CheckCircle2 size={18} aria-hidden="true" />
            <span>{successMessage}</span>
            <button type="button" aria-label="Dismiss success message" onClick={() => setSuccessMessage("")}>
              <X size={16} />
            </button>
          </div>
        )}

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

        <section className="analytics-grid" aria-label="Device and alert analytics">
          <article className="analytics-panel" aria-labelledby="device-analytics-title">
            <div className="analytics-heading">
              <span className="analytics-icon device-analytics-icon" aria-hidden="true">
                <BarChart3 size={18} />
              </span>
              <div>
                <p className="eyebrow">Device breakdown</p>
                <h2 id="device-analytics-title">Device analytics</h2>
              </div>
            </div>
            {analyticsLoading && (
              <div className="analytics-state" role="status">
                <LoaderCircle size={18} className="loading-spinner" /> Loading device analytics...
              </div>
            )}
            {!analyticsLoading && analyticsError && (
              <div className="analytics-state analytics-error" role="alert">
                <CircleAlert size={18} />
                <span>{analyticsError}</span>
              </div>
            )}
            {!analyticsLoading && !analyticsError && analytics && (
              <div className="type-breakdown">
                {analytics.device_types.map((item) => {
                  const onlineWidth = item.total ? (item.online / item.total) * 100 : 0;
                  return (
                    <div className="type-breakdown-row" key={item.device_type}>
                      <div className="type-breakdown-label">
                        <span>{item.device_type}</span>
                        <strong>{item.total}</strong>
                      </div>
                      <div
                        className="stacked-bar"
                        role="img"
                        aria-label={`${item.device_type}: ${item.online} online, ${item.offline} offline`}
                      >
                        <span className="stacked-online" style={{ width: `${onlineWidth}%` }} />
                        <span className="stacked-offline" style={{ width: `${100 - onlineWidth}%` }} />
                      </div>
                      <div className="bar-legend">
                        <span><i className="legend-online" />{item.online} online</span>
                        <span><i className="legend-offline" />{item.offline} offline</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </article>

          <article className="analytics-panel alert-analytics-panel" aria-labelledby="alert-analytics-title">
            <div className="analytics-heading">
              <span className="analytics-icon alert-analytics-icon" aria-hidden="true">
                <Bell size={18} />
              </span>
              <div>
                <p className="eyebrow">Alert activity</p>
                <h2 id="alert-analytics-title">Alert analytics</h2>
              </div>
            </div>
            {analyticsLoading && (
              <div className="analytics-state" role="status">
                <LoaderCircle size={18} className="loading-spinner" /> Loading alert analytics...
              </div>
            )}
            {!analyticsLoading && analyticsError && (
              <div className="analytics-state analytics-error" role="alert">
                <CircleAlert size={18} />
                <span>{analyticsError}</span>
              </div>
            )}
            {!analyticsLoading && !analyticsError && analytics && (
              <div className="alert-analytics-content">
                <div className="alert-metrics">
                  <div className="alert-metric">
                    <span>Total alerts</span>
                    <strong>{analytics.total_alerts}</strong>
                  </div>
                  <div className="alert-metric">
                    <span>Devices with repeated alerts</span>
                    <strong>{analytics.repeated_alert_devices.length}</strong>
                  </div>
                </div>

                <section className="repeated-alerts" aria-labelledby="repeated-alerts-title">
                  <h3 id="repeated-alerts-title">Repeated-alert devices</h3>
                  {analytics.repeated_alert_devices.length > 0 ? (
                    <div className="analytics-table-scroll">
                      <table className="analytics-table">
                        <thead>
                          <tr><th scope="col">Device</th><th scope="col">Alerts</th></tr>
                        </thead>
                        <tbody>
                          {analytics.repeated_alert_devices.map((device) => (
                            <tr key={device.device_id}>
                              <td>
                                <strong>{device.device_name}</strong>
                                <small>{device.device_id}</small>
                              </td>
                              <td><span className="alert-count">{device.alert_count}</span></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p className="analytics-empty">No devices have repeated alerts.</p>
                  )}
                </section>

                <section className="latest-alerts" aria-labelledby="latest-alerts-title">
                  <h3 id="latest-alerts-title">Latest alerts</h3>
                  {analytics.latest_alerts.length > 0 ? (
                    <ul className="latest-alert-list">
                      {analytics.latest_alerts.map((alert) => (
                        <li className="latest-alert-item" key={alert.id}>
                          <div className="latest-alert-topline">
                            <strong>{alert.device_name}</strong>
                            <time dateTime={alert.timestamp}>{new Date(alert.timestamp).toLocaleString()}</time>
                          </div>
                          <p>{alert.message}</p>
                          <small>{alert.device_id}</small>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="analytics-empty">No alerts have been recorded.</p>
                  )}
                </section>
              </div>
            )}
          </article>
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

          <div className="filter-bar" role="search" aria-label="Filter device inventory">
            <label className="search-field">
              <span>Search</span>
              <span className="search-input-wrap">
                <Search size={16} aria-hidden="true" />
                <input
                  type="search"
                  placeholder="Search device names"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  aria-label="Search device names"
                />
              </span>
            </label>
            <label className="filter-select">
              <span>Status</span>
              <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
                <option value="">All statuses</option>
                <option value="online">Online</option>
                <option value="offline">Offline</option>
              </select>
            </label>
            <label className="filter-select">
              <span>Device type</span>
              <select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)}>
                <option value="">All types</option>
                <option value="router">Router</option>
                <option value="switch">Switch</option>
                <option value="server">Server</option>
              </select>
            </label>
            <button className="clear-filters-button" type="button" onClick={clearFilters}>
              Clear filters
            </button>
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
                <h3>{allDevices?.length ? "No matching devices" : "No devices yet"}</h3>
                <p>{allDevices?.length ? "Try a different search or clear the selected filters." : "Your device inventory is empty."}</p>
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

      {isFormOpen && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget && !isSubmitting) setIsFormOpen(false);
        }}>
          <section className="device-dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title">
            <div className="dialog-heading">
              <div>
                <p className="eyebrow">Inventory</p>
                <h2 id="dialog-title">Add a device</h2>
              </div>
              <button
                className="icon-button"
                type="button"
                aria-label="Close registration form"
                onClick={() => setIsFormOpen(false)}
                disabled={isSubmitting}
              >
                <X size={19} />
              </button>
            </div>
            <p className="dialog-description">Register a network device in NetPulse.</p>
            <form className="device-form" onSubmit={handleSubmit}>
              <label>
                Device name
                <input name="name" type="text" minLength="1" maxLength="100" required autoFocus placeholder="e.g. Chennai-Edge-Router" />
              </label>
              <label>
                Device type
                <select name="device_type" required defaultValue="router">
                  <option value="router">Router</option>
                  <option value="switch">Switch</option>
                  <option value="server">Server</option>
                </select>
              </label>
              <label>
                IP address
                <input name="ip_address" type="text" inputMode="decimal" required placeholder="e.g. 192.168.80.10" />
              </label>
              {formError && <p className="form-error" role="alert">{formError}</p>}
              <div className="form-actions">
                <button className="cancel-button" type="button" onClick={() => setIsFormOpen(false)} disabled={isSubmitting}>
                  Cancel
                </button>
                <button className="submit-button" type="submit" disabled={isSubmitting}>
                  {isSubmitting && <LoaderCircle size={16} className="loading-spinner" />}
                  {isSubmitting ? "Adding device..." : "Add device"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}

export default App;