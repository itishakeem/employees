/**
 * Typed WebSocket clients for real-time progress events.
 * AssignmentProgressSocket: WS /ws/assignments/{id}/progress
 * CampaignProgressSocket:   WS /api/outreach/{id}/progress
 * Both auto-reconnect with exponential backoff on unexpected disconnection.
 */
import type { ProgressEvent, CampaignProgressEvent } from "@/types";
import { BASE_URL } from "./api";

const WS_BASE = BASE_URL.replace(/^http/, "ws");

type Subscriber = (event: ProgressEvent) => void;

interface WebSocketSubscription {
  unsubscribe: () => void;
}

type CampaignSubscriber = (event: CampaignProgressEvent) => void;

export class CampaignProgressSocket {
  private ws: WebSocket | null = null;
  private subscribers: Set<CampaignSubscriber> = new Set();
  private retryCount = 0;
  private maxRetries = 5;
  private closed = false;

  constructor(private readonly campaignId: string) {}

  connect(): void {
    if (this.closed) return;
    const url = `${WS_BASE}/api/outreach/${this.campaignId}/progress`;

    try {
      this.ws = new WebSocket(url);
    } catch {
      this.scheduleReconnect();
      return;
    }

    this.ws.onopen = () => {
      this.retryCount = 0;
    };

    this.ws.onmessage = (evt: MessageEvent) => {
      try {
        const event = JSON.parse(evt.data as string) as CampaignProgressEvent;
        if (event.type === "ping") return;
        this.subscribers.forEach((fn) => fn(event));
      } catch {
        // Malformed message — ignore
      }
    };

    this.ws.onclose = () => {
      if (!this.closed) this.scheduleReconnect();
    };

    this.ws.onerror = () => {
      this.ws?.close();
    };
  }

  private scheduleReconnect(): void {
    if (this.closed || this.retryCount >= this.maxRetries) return;
    const delay = Math.min(1000 * 2 ** this.retryCount, 30000);
    this.retryCount++;
    setTimeout(() => this.connect(), delay);
  }

  subscribe(fn: CampaignSubscriber): { unsubscribe: () => void } {
    this.subscribers.add(fn);
    return { unsubscribe: () => this.subscribers.delete(fn) };
  }

  disconnect(): void {
    this.closed = true;
    this.ws?.close();
    this.ws = null;
    this.subscribers.clear();
  }
}

export class AssignmentProgressSocket {
  private ws: WebSocket | null = null;
  private subscribers: Set<Subscriber> = new Set();
  private retryCount = 0;
  private maxRetries = 5;
  private closed = false;

  constructor(private readonly assignmentId: string) {}

  connect(): void {
    if (this.closed) return;
    const url = `${WS_BASE}/ws/assignments/${this.assignmentId}/progress`;

    try {
      this.ws = new WebSocket(url);
    } catch {
      this.scheduleReconnect();
      return;
    }

    this.ws.onopen = () => {
      this.retryCount = 0;
    };

    this.ws.onmessage = (evt: MessageEvent) => {
      try {
        const event = JSON.parse(evt.data as string) as ProgressEvent;
        if (event.type === "ping") return; // keepalive — ignore
        this.subscribers.forEach((fn) => fn(event));
      } catch {
        // Malformed message — ignore
      }
    };

    this.ws.onclose = () => {
      if (!this.closed) {
        this.scheduleReconnect();
      }
    };

    this.ws.onerror = () => {
      this.ws?.close();
    };
  }

  private scheduleReconnect(): void {
    if (this.closed || this.retryCount >= this.maxRetries) return;
    const delay = Math.min(1000 * 2 ** this.retryCount, 30000);
    this.retryCount++;
    setTimeout(() => this.connect(), delay);
  }

  subscribe(fn: Subscriber): WebSocketSubscription {
    this.subscribers.add(fn);
    return {
      unsubscribe: () => this.subscribers.delete(fn),
    };
  }

  disconnect(): void {
    this.closed = true;
    this.ws?.close();
    this.ws = null;
    this.subscribers.clear();
  }
}
