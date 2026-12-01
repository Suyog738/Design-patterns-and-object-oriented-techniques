import { useSyncExternalStore } from "react";
import { WS_URL, type AlertDto } from "./api";

export type ConnectionStatus = "connecting" | "connected" | "down";

export interface ReadingFrame {
  device_id: string;
  value: number;
  unit: string;
  source: string;
  recorded_at: string;
  zone_id?: string;
}

export interface StateFrame {
  device_id: string;
  location_id: string | null;
  zone_id: string | null;
  previous_state: string;
  state: string;
}

export type RealtimeEvent =
  | { type: "connected"; payload: Record<string, never> }
  | { type: "reading.created"; payload: ReadingFrame }
  | { type: "alert.created"; payload: AlertDto }
  | { type: "actuator.state_changed"; payload: StateFrame };

type EventHandler = (event: RealtimeEvent) => void;
type StatusHandler = () => void;

const eventHandlers = new Set<EventHandler>();
const statusHandlers = new Set<StatusHandler>();

let status: ConnectionStatus = "down";
let started = false;
let retryDelay = 1000;

function setStatus(next: ConnectionStatus) {
  if (status === next) return;
  status = next;
  statusHandlers.forEach((handler) => handler());
}

function connect() {
  setStatus("connecting");

  const socket = new WebSocket(WS_URL);

  socket.onopen = () => {
    retryDelay = 1000;
    setStatus("connected");
  };

  socket.onmessage = (message) => {
    let event: RealtimeEvent;
    try {
      event = JSON.parse(message.data) as RealtimeEvent;
    } catch {
      return;
    }
    eventHandlers.forEach((handler) => handler(event));
  };

  // onerror is always followed by onclose, so reconnect from here.
  socket.onclose = () => {
    setStatus("down");
    window.setTimeout(connect, retryDelay);
    retryDelay = Math.min(retryDelay * 2, 10_000);
  };
}

function start() {
  if (started) return;
  started = true;
  connect();
}

export function subscribeToEvents(handler: EventHandler): () => void {
  start();
  eventHandlers.add(handler);
  return () => {
    eventHandlers.delete(handler);
  };
}

export function subscribeToStatus(handler: StatusHandler): () => void {
  start();
  statusHandlers.add(handler);
  return () => {
    statusHandlers.delete(handler);
  };
}

export function getConnectionStatus(): ConnectionStatus {
  return status;
}

export function useConnectionStatus(): ConnectionStatus {
  return useSyncExternalStore(subscribeToStatus, getConnectionStatus);
}