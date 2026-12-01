import { useEffect, useState } from "react";
import {
  fetchActuatorExecutions,
  fetchDevices,
  type ActuatorExecutionDto,
  type DeviceDto,
} from "../services/api";

export default function ExecutionLog() {
  const [executions, setExecutions] = useState<ActuatorExecutionDto[]>([]);
  const [actuators, setActuators] = useState<DeviceDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadExecutions() {
    try {
      setLoading(true);
      setError("");
      setExecutions(await fetchActuatorExecutions(20));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load execution log.",
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let cancelled = false;

    Promise.all([fetchDevices(), fetchActuatorExecutions(20)])
      .then(([devices, initialExecutions]) => {
        if (cancelled) return;
        setActuators(devices.filter((d) => d.role === "actuator"));
        setExecutions(initialExecutions);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load execution log.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  function deviceName(id: string): string {
    return (
      actuators.find((device) => device.id === id)?.display_name ||
      `${id.slice(0, 8)}…`
    );
  }

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold text-emerald-700">
            Actuator Execution Log
          </h3>
          <p className="mt-1 text-sm text-slate-500">
            Every command that passes the state guard in Controls goes through
            logging → max run time → simulation adapter. Rejected commands never
            reach the port, so they only appear in the command history.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadExecutions()}
          disabled={loading}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {error && (
        <p role="alert" className="mt-4 text-sm text-red-600">
          {error}
        </p>
      )}

      {!loading && executions.length === 0 ? (
        <p className="mt-6 rounded-lg border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">
          No executions yet. Send a command from Controls to see it here.
        </p>
      ) : (
        <div className="mt-6 overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="border-b text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2 pr-4">Time</th>
                <th className="py-2 pr-4">Device</th>
                <th className="py-2 pr-4">Result</th>
                <th className="py-2 pr-4">Policies</th>
                <th className="py-2">Message</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {executions.map((execution) => (
                <tr key={execution.id}>
                  <td className="whitespace-nowrap py-2 pr-4 text-slate-600">
                    {new Date(execution.created_at).toLocaleString()}
                  </td>
                  <td className="py-2 pr-4 text-slate-900">
                    {deviceName(execution.device_id)}
                  </td>
                  <td className="py-2 pr-4">
                    <span
                      className={`rounded-full px-2 py-1 text-xs font-medium ${
                        execution.success
                          ? "bg-emerald-100 text-emerald-700"
                          : "bg-red-100 text-red-700"
                      }`}
                    >
                      {execution.success ? "success" : "failed"}
                    </span>
                  </td>
                  <td className="py-2 pr-4">
                    <div className="flex flex-wrap gap-1">
                      {execution.policy_applied.map((policy) => (
                        <span
                          key={policy}
                          className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600"
                        >
                          {policy}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="py-2 text-slate-600">
                    {execution.message ?? "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}