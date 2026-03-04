"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
    LayoutDashboard, Bot, MessageSquare, History,
    Plus, Trash2, Edit2, Save, X, Play, Zap,
    Activity, Terminal, Power, ChevronRight,
    CheckCircle, XCircle, AlertCircle, RefreshCw, Settings
} from "lucide-react";
import { PipelinesView } from "./PipelinesView";
import { apiFetch, API_BASE } from "@/lib/api";
import type { Agent, ChatMessage, Execution, Tool, OrchestratorEvent } from "@/lib/types";

// ─── Small Reusable UI ────────────────────────────────────────────
const Pill = ({ label, color = "white" }: { label: string; color?: string }) => (
    <span className={`font-mono text-[9px] tracking-widest border px-2 py-0.5 uppercase`}
        style={{ borderColor: `${color}30`, color }}>
        {label}
    </span>
);

const GlassCard = ({ children, className = "" }: { children: React.ReactNode; className?: string }) => (
    <div className={`glass rounded-none p-6 ${className}`}>{children}</div>
);

function Spinner() {
    return <div className="h-3 w-3 rounded-full border border-t-[#00D1FF] border-white/20 animate-spin" />;
}

// ─── Auth ─────────────────────────────────────────────────────────
function AuthScreen({ onAuth }: { onAuth: (key: string) => void }) {
    const [username, setUsername] = useState("");
    const [password, setPassword] = useState("");
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    const handleLogin = async () => {
        if (!username || !password) return;
        setLoading(true);
        setError("");
        try {
            const res = await fetch(`${API_BASE}/auth/token`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ username, password })
            });

            if (!res.ok) {
                // Fallback: If they provided a raw API key, maybe they meant to use standard API key auth.
                if (username.toLowerCase() === "apikey") {
                    onAuth(password);
                    return;
                }
                throw new Error("Invalid valid credentials");
            }
            const data = await res.json();
            onAuth(data.access_token);
        } catch (err) {
            setError(err instanceof Error ? err.message : String(err));
            setLoading(false);
        }
    };

    return (
        <div className="fixed inset-0 bg-black z-50 flex items-center justify-center">
            <motion.div
                initial={{ opacity: 0, y: 24 }}
                animate={{ opacity: 1, y: 0 }}
                className="glass p-10 w-full max-w-md"
            >
                <div className="text-center mb-8">
                    <div className="flex items-center justify-center gap-3 mb-2">
                        <Zap size={16} className="text-[#00D1FF]" />
                        <h1 className="text-3xl font-black italic tracking-tighter">AIKRA_CORE</h1>
                    </div>
                    <p className="font-mono text-[10px] text-[#555] tracking-[0.4em]">NEXUS AUTH TERMINAL</p>
                </div>

                {error && <div className="mb-4 text-red-400 font-mono text-xs border border-red-500/20 bg-red-500/10 p-2">{error}</div>}

                <input
                    placeholder="Username"
                    value={username}
                    onChange={e => setUsername(e.target.value)}
                    className="w-full bg-black border border-white/10 px-4 py-3 font-mono text-sm text-white placeholder:text-[#444] outline-none focus:border-[#00D1FF]/40 transition-colors mb-3"
                />
                <input
                    type="password"
                    placeholder="Password (or raw API key if username=apikey)"
                    value={password}
                    onChange={e => setPassword(e.target.value)}
                    onKeyDown={e => e.key === "Enter" && handleLogin()}
                    className="w-full bg-black border border-white/10 px-4 py-3 font-mono text-sm text-white placeholder:text-[#444] outline-none focus:border-[#00D1FF]/40 transition-colors mb-4"
                />
                <button
                    onClick={handleLogin}
                    disabled={loading}
                    className="w-full border border-white/15 py-3 font-mono text-[10px] tracking-[0.3em] uppercase hover:border-[#00D1FF]/50 transition-colors disabled:opacity-50"
                >
                    {loading ? <Spinner /> : "Establish Link"}
                </button>
            </motion.div>
        </div>
    );
}


// ─── Sidebar ──────────────────────────────────────────────────────
const NAV = [
    { id: "dashboard", label: "Nexus", icon: LayoutDashboard },
    { id: "agents", label: "Agents", icon: Bot },
    { id: "pipelines", label: "Pipelines", icon: Activity },
    { id: "chat", label: "Chat", icon: MessageSquare },
    { id: "executions", label: "Executions", icon: History },
];

function Sidebar({ view, onView, onLogout }: { view: string; onView: (v: string) => void; onLogout: () => void }) {
    return (
        <aside className="w-[200px] shrink-0 glass border-r border-white/5 flex flex-col">
            <div className="p-6 border-b border-white/5">
                <h1 className="font-black italic tracking-tighter text-xl">AIKRA_CORE</h1>
                <p className="font-mono text-[9px] text-[#555] tracking-widest mt-0.5">ENTERPRISE</p>
            </div>
            <nav className="flex-1 p-3 space-y-1">
                {NAV.map(({ id, label, icon: Icon }) => (
                    <button
                        key={id}
                        onClick={() => onView(id)}
                        className={`w-full flex items-center gap-3 px-3 py-2.5 font-mono text-[11px] tracking-widest uppercase transition-all ${view === id ? "text-[#00D1FF] border-l-2 border-[#00D1FF] bg-[#00D1FF]/5" : "text-[#555] hover:text-white border-l-2 border-transparent"
                            }`}
                    >
                        <Icon size={12} />
                        {label}
                    </button>
                ))}
            </nav>
            <button
                onClick={onLogout}
                className="m-3 p-3 font-mono text-[10px] text-[#555] hover:text-white border border-white/5 hover:border-white/15 transition-all flex items-center gap-2 uppercase tracking-widest"
            >
                <Power size={10} />Terminate
            </button>
        </aside>
    );
}

// ─── Dashboard View ───────────────────────────────────────────────
function DashboardView({ agents, executions, events }: { agents: Agent[]; executions: Execution[]; events: OrchestratorEvent[] }) {
    const successRate = executions.length
        ? Math.round((executions.filter(e => e.success).length / executions.length) * 100) : 0;
    const avgDuration = executions.length
        ? Math.round(executions.slice(0, 10).reduce((s, e) => s + (e.duration_ms || 0), 0) / Math.min(executions.length, 10)) : 0;

    return (
        <div className="p-8 space-y-8">
            <div>
                <p className="font-mono text-[10px] text-[#555] tracking-[0.3em] mb-2">SYSTEM_STATUS // REAL_TIME</p>
                <h2 className="text-3xl font-black italic tracking-tighter">Nexus Overview</h2>
            </div>

            {/* Metrics */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                {[
                    { label: "Active Agents", value: agents.filter(a => a.enabled).length, color: "#00D1FF" },
                    { label: "Runs Today", value: executions.length, color: "#FFB800" },
                    { label: "Success Rate", value: `${successRate}%`, color: "#00D1FF" },
                    { label: "Avg Latency", value: `${avgDuration}ms`, color: "#888" },
                ].map(m => (
                    <GlassCard key={m.label}>
                        <div className="font-mono text-[10px] text-[#555] uppercase tracking-widest mb-2">{m.label}</div>
                        <div className="text-2xl font-black" style={{ color: m.color }}>{m.value}</div>
                    </GlassCard>
                ))}
            </div>

            {/* Agent Cards */}
            <div>
                <div className="font-mono text-[10px] text-[#555] tracking-widest uppercase border-b border-white/5 pb-3 mb-4">
                    Agent Fleet [{agents.length}]
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    {agents.map((a, i) => (
                        <motion.div key={a.name} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.06 }}>
                            <GlassCard>
                                <div className="flex items-center justify-between mb-3">
                                    <div className="flex items-center gap-2">
                                        <span className={`h-1.5 w-1.5 rounded-full ${a.enabled ? "bg-[#00D1FF]" : "bg-[#333]"}`}
                                            style={a.enabled ? { boxShadow: "0 0 6px #00D1FF" } : {}} />
                                        <span className="font-mono text-sm font-semibold">{a.name.toUpperCase()}</span>
                                    </div>
                                    <Pill label={a.enabled ? "ONLINE" : "OFF"} color={a.enabled ? "#00D1FF" : "#555"} />
                                </div>
                                <p className="text-[#555] text-xs mb-3 line-clamp-2">{a.description || a.system_prompt.slice(0, 80)}...</p>
                                <div className="flex flex-wrap gap-1">
                                    {(a.allowed_tools || []).map(t => <Pill key={t} label={t} />)}
                                    {(a.sub_agents || []).map(s => <Pill key={s} label={`⟶${s}`} color="#FFB800" />)}
                                </div>
                            </GlassCard>
                        </motion.div>
                    ))}
                </div>
            </div>

            {/* Live Events */}
            <div>
                <div className="font-mono text-[10px] text-[#555] tracking-widest uppercase border-b border-white/5 pb-3 mb-4 flex items-center gap-2">
                    <Activity size={10} /> Live Event Stream
                </div>
                <div className="space-y-1 max-h-48 overflow-y-auto">
                    {events.slice(-20).reverse().map((ev, i) => (
                        <div key={i} className="font-mono text-[10px] text-[#555] flex gap-3 hover:text-white/60 transition-colors">
                            <span className="text-[#333] shrink-0">{new Date(ev.timestamp).toLocaleTimeString()}</span>
                            <span className="text-[#00D1FF]">{ev.type}</span>
                            <span className="truncate">{JSON.stringify(ev.data).slice(0, 60)}</span>
                        </div>
                    ))}
                    {events.length === 0 && (
                        <div className="font-mono text-[10px] text-[#333] animate-pulse">// Waiting for events...</div>
                    )}
                </div>
            </div>
        </div>
    );
}

// ─── Agent Editor Modal ───────────────────────────────────────────
function AgentEditorModal({
    agent, allAgents, tools, onSave, onClose
}: {
    agent?: Agent;
    allAgents: Agent[];
    tools: Tool[];
    onSave: (name: string, data: Partial<Agent>) => Promise<void>;
    onClose: () => void;
}) {
    const isNew = !agent;
    const [form, setForm] = useState<Partial<Agent> & { name: string }>({
        name: agent?.name || "",
        display_name: agent?.display_name || "",
        description: agent?.description || "",
        system_prompt: agent?.system_prompt || "",
        allowed_tools: agent?.allowed_tools || [],
        sub_agents: agent?.sub_agents || [],
        temperature: agent?.temperature ?? 0.7,
        memory_limit: agent?.memory_limit ?? 10,
        channels: agent?.channels || ["web"],
        enabled: agent?.enabled ?? true,
    });
    const [saving, setSaving] = useState(false);

    const toggle = (arr: string[], val: string) =>
        arr.includes(val) ? arr.filter(x => x !== val) : [...arr, val];

    const handleSave = async () => {
        if (!form.name || !form.system_prompt) return;
        setSaving(true);
        await onSave(form.name, form);
        setSaving(false);
        onClose();
    };

    return (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
            <motion.div
                initial={{ opacity: 0, scale: 0.97 }}
                animate={{ opacity: 1, scale: 1 }}
                className="glass w-full max-w-2xl max-h-[90vh] overflow-y-auto"
            >
                <div className="flex items-center justify-between p-6 border-b border-white/5">
                    <h3 className="font-mono text-sm tracking-widest uppercase">{isNew ? "Create Agent" : `Edit: ${agent?.name}`}</h3>
                    <button onClick={onClose}><X size={16} className="text-[#555] hover:text-white" /></button>
                </div>

                <div className="p-6 space-y-5">
                    <div className="grid grid-cols-2 gap-4">
                        <div>
                            <label className="font-mono text-[10px] text-[#555] tracking-widest block mb-1">NAME (id)*</label>
                            <input
                                disabled={!isNew}
                                value={form.name}
                                onChange={e => setForm({ ...form, name: e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, "") })}
                                className="w-full bg-black border border-white/10 px-3 py-2 font-mono text-sm outline-none focus:border-[#00D1FF]/40 disabled:opacity-40"
                            />
                        </div>
                        <div>
                            <label className="font-mono text-[10px] text-[#555] tracking-widest block mb-1">DISPLAY NAME</label>
                            <input
                                value={form.display_name}
                                onChange={e => setForm({ ...form, display_name: e.target.value })}
                                className="w-full bg-black border border-white/10 px-3 py-2 font-mono text-sm outline-none focus:border-[#00D1FF]/40"
                            />
                        </div>
                    </div>

                    <div>
                        <label className="font-mono text-[10px] text-[#555] tracking-widest block mb-1">DESCRIPTION</label>
                        <input
                            value={form.description}
                            onChange={e => setForm({ ...form, description: e.target.value })}
                            className="w-full bg-black border border-white/10 px-3 py-2 font-mono text-sm outline-none focus:border-[#00D1FF]/40"
                        />
                    </div>

                    <div>
                        <label className="font-mono text-[10px] text-[#555] tracking-widest block mb-1">SYSTEM PROMPT*</label>
                        <textarea
                            rows={5}
                            value={form.system_prompt}
                            onChange={e => setForm({ ...form, system_prompt: e.target.value })}
                            className="w-full bg-black border border-white/10 px-3 py-2 font-mono text-sm outline-none focus:border-[#00D1FF]/40 resize-none"
                        />
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                        <div>
                            <label className="font-mono text-[10px] text-[#555] tracking-widest block mb-1">TEMPERATURE: {form.temperature}</label>
                            <input
                                type="range" min={0} max={2} step={0.1}
                                value={form.temperature}
                                onChange={e => setForm({ ...form, temperature: parseFloat(e.target.value) })}
                                className="w-full accent-[#00D1FF]"
                            />
                        </div>
                        <div>
                            <label className="font-mono text-[10px] text-[#555] tracking-widest block mb-1">MEMORY LIMIT</label>
                            <input
                                type="number" min={1} max={100}
                                value={form.memory_limit}
                                onChange={e => setForm({ ...form, memory_limit: parseInt(e.target.value) })}
                                className="w-full bg-black border border-white/10 px-3 py-2 font-mono text-sm outline-none focus:border-[#00D1FF]/40"
                            />
                        </div>
                    </div>

                    {tools.length > 0 && (
                        <div>
                            <label className="font-mono text-[10px] text-[#555] tracking-widest block mb-2">ALLOWED TOOLS</label>
                            <div className="flex flex-wrap gap-2">
                                {tools.map(t => (
                                    <button
                                        key={t.name}
                                        onClick={() => setForm({ ...form, allowed_tools: toggle(form.allowed_tools || [], t.name) })}
                                        className={`font-mono text-[10px] px-3 py-1.5 border transition-all ${form.allowed_tools?.includes(t.name) ? "border-[#00D1FF] text-[#00D1FF] bg-[#00D1FF]/10" : "border-white/10 text-[#555] hover:border-white/30"
                                            }`}
                                    >
                                        {t.name}
                                    </button>
                                ))}
                            </div>
                        </div>
                    )}

                    <div>
                        <label className="font-mono text-[10px] text-[#555] tracking-widest block mb-2">SUB-AGENTS (spawn on run)</label>
                        <div className="flex flex-wrap gap-2">
                            {allAgents.filter(a => a.name !== form.name).map(a => (
                                <button
                                    key={a.name}
                                    onClick={() => setForm({ ...form, sub_agents: toggle(form.sub_agents || [], a.name) })}
                                    className={`font-mono text-[10px] px-3 py-1.5 border transition-all ${form.sub_agents?.includes(a.name) ? "border-[#FFB800] text-[#FFB800] bg-[#FFB800]/10" : "border-white/10 text-[#555] hover:border-white/30"
                                        }`}
                                >
                                    ⟶ {a.name}
                                </button>
                            ))}
                            {allAgents.length === 0 && <span className="font-mono text-[10px] text-[#333]">No other agents</span>}
                        </div>
                    </div>

                    <div className="flex items-center gap-3">
                        <button
                            onClick={() => setForm({ ...form, enabled: !form.enabled })}
                            className={`font-mono text-[10px] px-3 py-1.5 border transition-all ${form.enabled ? "border-[#00D1FF] text-[#00D1FF]" : "border-[#555] text-[#555]"
                                }`}
                        >
                            {form.enabled ? "✓ ENABLED" : "DISABLED"}
                        </button>
                    </div>
                </div>

                <div className="p-6 border-t border-white/5 flex justify-end gap-3">
                    <button onClick={onClose} className="font-mono text-[10px] text-[#555] hover:text-white tracking-widest uppercase px-4 py-2 transition-colors">
                        Cancel
                    </button>
                    <button
                        onClick={handleSave}
                        disabled={saving || !form.name || !form.system_prompt}
                        className="font-mono text-[10px] tracking-widest uppercase px-6 py-2 bg-[#00D1FF] text-black font-bold hover:bg-[#00D1FF]/80 disabled:opacity-40 transition-all flex items-center gap-2"
                    >
                        {saving ? <Spinner /> : <Save size={10} />}
                        {isNew ? "Create" : "Save"}
                    </button>
                </div>
            </motion.div>
        </div>
    );
}

// ─── Agents View ──────────────────────────────────────────────────
function AgentsView({
    agents, tools, onRefresh
}: {
    agents: Agent[];
    tools: Tool[];
    onRefresh: () => void;
}) {
    const [editing, setEditing] = useState<Agent | null | "new">(null);
    const [deleting, setDeleting] = useState<string | null>(null);

    const handleSave = async (name: string, data: Partial<Agent>) => {
        const existing = agents.find(a => a.name === name);
        if (existing) {
            await apiFetch(`/admin/agents/${name}`, { method: "PUT", body: JSON.stringify(data) });
        } else {
            await apiFetch("/admin/agents", { method: "POST", body: JSON.stringify(data) });
        }
        onRefresh();
    };

    const handleDelete = async (name: string) => {
        setDeleting(name);
        await apiFetch(`/admin/agents/${name}`, { method: "DELETE" });
        setDeleting(null);
        onRefresh();
    };

    return (
        <div className="p-8">
            <div className="flex items-end justify-between mb-8">
                <div>
                    <p className="font-mono text-[10px] text-[#555] tracking-[0.3em] mb-2">AGENT_FLEET // CRUD</p>
                    <h2 className="text-3xl font-black italic tracking-tighter">Agents</h2>
                </div>
                <button
                    onClick={() => setEditing("new")}
                    className="flex items-center gap-2 px-4 py-2.5 bg-[#00D1FF] text-black font-mono text-[10px] font-bold tracking-widest uppercase hover:bg-[#00D1FF]/80 transition-all"
                >
                    <Plus size={10} /> New Agent
                </button>
            </div>

            <div className="space-y-3">
                {agents.map(agent => (
                    <motion.div
                        key={agent.name}
                        initial={{ opacity: 0, x: -8 }}
                        animate={{ opacity: 1, x: 0 }}
                        className="glass p-5 flex items-center gap-4"
                    >
                        <span className={`h-2 w-2 rounded-full shrink-0 ${agent.enabled ? "bg-[#00D1FF]" : "bg-[#333]"}`}
                            style={agent.enabled ? { boxShadow: "0 0 5px #00D1FF" } : {}} />
                        <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-3 mb-1">
                                <span className="font-mono font-semibold">{agent.name}</span>
                                {agent.display_name && <span className="text-[#555] text-xs">{agent.display_name}</span>}
                            </div>
                            <p className="text-[#555] text-xs truncate">{agent.description || agent.system_prompt.slice(0, 80)}</p>
                            <div className="flex flex-wrap gap-1 mt-2">
                                {(agent.allowed_tools || []).map(t => <Pill key={t} label={t} />)}
                                {(agent.sub_agents || []).map(s => <Pill key={s} label={`⟶${s}`} color="#FFB800" />)}
                            </div>
                        </div>
                        <div className="flex items-center gap-1 shrink-0">
                            <Pill label={`T:${agent.temperature}`} color="#555" />
                            <Pill label={`M:${agent.memory_limit}`} color="#555" />
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                            <button onClick={() => setEditing(agent)} className="p-2 text-[#555] hover:text-white transition-colors">
                                <Edit2 size={12} />
                            </button>
                            <button
                                onClick={() => handleDelete(agent.name)}
                                disabled={deleting === agent.name}
                                className="p-2 text-[#555] hover:text-red-400 transition-colors"
                            >
                                {deleting === agent.name ? <Spinner /> : <Trash2 size={12} />}
                            </button>
                        </div>
                    </motion.div>
                ))}
            </div>

            {(editing === "new" || (editing && typeof editing !== "string")) && (
                <AgentEditorModal
                    agent={editing === "new" ? undefined : editing as Agent}
                    allAgents={agents}
                    tools={tools}
                    onSave={handleSave}
                    onClose={() => setEditing(null)}
                />
            )}
        </div>
    );
}

// ─── Chat View ────────────────────────────────────────────────────
function ChatView({ agents }: { agents: Agent[] }) {
    const [selectedAgent, setSelectedAgent] = useState<string>("auto");
    const [messages, setMessages] = useState<ChatMessage[]>([]);
    const [input, setInput] = useState("");
    const [loading, setLoading] = useState(false);
    const bottomRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages]);

    const send = async () => {
        if (!input.trim() || loading) return;
        const userInput = input;
        const userMsg: ChatMessage = { role: "user", content: userInput, timestamp: new Date().toISOString() };

        // Add user message, and a placeholder for assistant's response
        setMessages(prev => [...prev, userMsg, { role: "assistant", content: "", timestamp: new Date().toISOString() }]);
        setInput("");
        setLoading(true);

        try {
            const reqBody: Record<string, unknown> = {
                message: userInput,
                user_id: "dashboard_operator",
                session_id: "dashboard_session"
            };
            if (selectedAgent !== "auto") reqBody.agent = selectedAgent;

            const key = localStorage.getItem("aikra_key") || "";
            const res = await fetch(`${API_BASE}/chat/stream`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-API-Key": key,
                },
                body: JSON.stringify(reqBody)
            });

            if (!res.ok) {
                const errText = await res.text();
                throw new Error(`${res.status}: ${errText || res.statusText}`);
            }

            const reader = res.body?.getReader();
            const decoder = new TextDecoder();
            let isDone = false;
            let currentAgent = "";
            let streamedContent = "";

            while (reader && !isDone) {
                const { value, done } = await reader.read();
                if (done) {
                    isDone = true;
                    break;
                }
                const chunk = decoder.decode(value, { stream: true });
                const lines = chunk.split("\n");

                for (const line of lines) {
                    if (line.startsWith("data: ")) {
                        const dataStr = line.slice(6);
                        if (dataStr === "[DONE]") {
                            isDone = true;
                            break;
                        }
                        try {
                            const data = JSON.parse(dataStr);
                            if (data.agent) {
                                currentAgent = data.agent;
                            } else if (data.token) {
                                streamedContent += data.token;
                            }
                            // Update last message
                            setMessages(prev => {
                                const newMsgs = [...prev];
                                newMsgs[newMsgs.length - 1] = {
                                    ...newMsgs[newMsgs.length - 1],
                                    content: streamedContent,
                                    agent: currentAgent || newMsgs[newMsgs.length - 1].agent
                                };
                                return newMsgs;
                            });
                        } catch (e) {
                            // ignore malformed JSON from partial chunks
                        }
                    }
                }
            }
        } catch (err: unknown) {
            setMessages(prev => {
                const newMsgs = [...prev];
                newMsgs[newMsgs.length - 1] = {
                    ...newMsgs[newMsgs.length - 1],
                    content: `ERROR: ${err instanceof Error ? err.message : String(err)}`
                };
                return newMsgs;
            });
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="p-8 flex flex-col h-full" style={{ height: "calc(100vh - 0px)" }}>
            <div className="flex items-end justify-between mb-6 shrink-0">
                <div>
                    <p className="font-mono text-[10px] text-[#555] tracking-[0.3em] mb-2">OPERATOR_TERMINAL</p>
                    <h2 className="text-3xl font-black italic tracking-tighter">Chat</h2>
                </div>
                <div className="flex items-center gap-2">
                    <span className="font-mono text-[10px] text-[#555]">Agent:</span>
                    <select
                        value={selectedAgent}
                        onChange={e => setSelectedAgent(e.target.value)}
                        className="bg-black border border-white/10 px-3 py-1.5 font-mono text-xs text-white outline-none focus:border-[#00D1FF]/40"
                    >
                        <option value="auto">Auto-Route</option>
                        {agents.map(a => <option key={a.name} value={a.name}>{a.display_name || a.name}</option>)}
                    </select>
                </div>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto space-y-4 mb-4 min-h-0">
                {messages.length === 0 && (
                    <div className="h-full flex items-center justify-center">
                        <div className="text-center font-mono text-[#333] text-sm">
                            <Terminal size={24} className="mx-auto mb-3 text-[#222]" />
                            <p>// Send a command to any agent</p>
                            <p className="text-[10px] mt-1 text-[#222]">Auto-route lets AikraCore choose the best agent</p>
                        </div>
                    </div>
                )}
                {messages.map((msg, i) => (
                    <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
                        <div className={`max-w-[75%] space-y-1`}>
                            {msg.role === "assistant" && (
                                <div className="flex items-center gap-2 mb-1">
                                    {msg.agent && <span className="font-mono text-[9px] text-[#00D1FF] tracking-widest">[{msg.agent}]</span>}
                                    {msg.run_id && <span className="font-mono text-[8px] text-[#333]">{msg.run_id.slice(0, 8)}</span>}
                                    {msg.duration_ms && <span className="font-mono text-[8px] text-[#333]">{msg.duration_ms}ms</span>}
                                </div>
                            )}
                            <div className={`px-4 py-3 font-mono text-sm leading-relaxed ${msg.role === "user"
                                ? "bg-[#00D1FF]/10 border border-[#00D1FF]/20 text-white"
                                : "glass text-white/90"
                                }`}>
                                {msg.content}
                            </div>
                            {/* Tool calls */}
                            {msg.tool_calls && msg.tool_calls.length > 0 && (
                                <div className="space-y-1">
                                    {msg.tool_calls.map((tc, j) => (
                                        <div key={j} className="font-mono text-[9px] text-[#555] flex items-center gap-2 pl-2 border-l border-[#00D1FF]/20">
                                            {tc.success ? <CheckCircle size={8} className="text-green-400" /> : <XCircle size={8} className="text-red-400" />}
                                            Tool: {tc.tool}
                                        </div>
                                    ))}
                                </div>
                            )}
                            {/* Sub-agents */}
                            {msg.sub_agents && msg.sub_agents.length > 0 && (
                                <div className="space-y-1">
                                    {msg.sub_agents.map((sa, j) => (
                                        <div key={j} className="font-mono text-[9px] text-[#555] flex items-center gap-2 pl-2 border-l border-[#FFB800]/20">
                                            {sa.success ? <CheckCircle size={8} className="text-green-400" /> : <XCircle size={8} className="text-red-400" />}
                                            Sub-agent: {sa.agent}
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>
                ))}
                {loading && (
                    <div className="flex justify-start">
                        <div className="glass px-4 py-3 flex items-center gap-2 font-mono text-xs text-[#555]">
                            <Spinner /> Orchestrating...
                        </div>
                    </div>
                )}
                <div ref={bottomRef} />
            </div>

            {/* Input */}
            <div className="flex gap-3 shrink-0">
                <input
                    value={input}
                    onChange={e => setInput(e.target.value)}
                    onKeyDown={e => e.key === "Enter" && !e.shiftKey && send()}
                    placeholder="Issue command..."
                    className="flex-1 bg-black border border-white/10 px-4 py-3 font-mono text-sm text-white placeholder:text-[#333] outline-none focus:border-[#00D1FF]/40 transition-colors"
                />
                <button
                    onClick={send}
                    disabled={loading || !input.trim()}
                    className="px-5 py-3 bg-[#00D1FF] text-black font-mono font-bold text-[10px] tracking-widest uppercase hover:bg-[#00D1FF]/80 disabled:opacity-40 transition-all flex items-center gap-2"
                >
                    <Play size={10} />Run
                </button>
            </div>
        </div>
    );
}

// ─── Executions View ──────────────────────────────────────────────
function ExecutionsView({ executions, onRefresh }: { executions: Execution[]; onRefresh: () => void }) {
    const [expanded, setExpanded] = useState<string | null>(null);

    return (
        <div className="p-8">
            <div className="flex items-end justify-between mb-8">
                <div>
                    <p className="font-mono text-[10px] text-[#555] tracking-[0.3em] mb-2">RUN_HISTORY // AUDIT_LOG</p>
                    <h2 className="text-3xl font-black italic tracking-tighter">Executions</h2>
                </div>
                <button onClick={onRefresh} className="p-2 text-[#555] hover:text-white transition-colors">
                    <RefreshCw size={14} />
                </button>
            </div>

            <div className="space-y-2">
                {executions.map((ex, i) => (
                    <motion.div key={ex.id} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.03 }}>
                        <div
                            className="glass p-4 cursor-pointer hover:border-white/10 transition-all"
                            onClick={() => setExpanded(expanded === ex.id ? null : ex.id)}
                        >
                            <div className="flex items-center gap-4">
                                {ex.success
                                    ? <CheckCircle size={12} className="text-green-400 shrink-0" />
                                    : <XCircle size={12} className="text-red-400 shrink-0" />}
                                <div className="flex-1 min-w-0">
                                    <div className="flex items-center gap-3 mb-0.5">
                                        <span className="font-mono text-xs font-semibold text-[#00D1FF]">[{ex.agent || "unknown"}]</span>
                                        <span className="font-mono text-[9px] text-[#333]">{ex.id.slice(0, 8)}</span>
                                    </div>
                                    <p className="font-mono text-xs text-white/70 truncate">{ex.message}</p>
                                </div>
                                <div className="flex items-center gap-3 shrink-0 font-mono text-[9px] text-[#555]">
                                    <span>{ex.duration_ms}ms</span>
                                    <span>{new Date(ex.created_at).toLocaleTimeString()}</span>
                                    <ChevronRight size={10} className={`transition-transform ${expanded === ex.id ? "rotate-90" : ""}`} />
                                </div>
                            </div>

                            <AnimatePresence>
                                {expanded === ex.id && (
                                    <motion.div
                                        initial={{ height: 0, opacity: 0 }}
                                        animate={{ height: "auto", opacity: 1 }}
                                        exit={{ height: 0, opacity: 0 }}
                                        className="overflow-hidden"
                                    >
                                        <div className="mt-4 pt-4 border-t border-white/5 space-y-3">
                                            <div>
                                                <p className="font-mono text-[9px] text-[#555] tracking-widest mb-1">RESPONSE</p>
                                                <p className="font-mono text-xs text-white/60 whitespace-pre-wrap">{ex.response || ex.error}</p>
                                            </div>
                                            {ex.tool_calls?.length > 0 && (
                                                <div>
                                                    <p className="font-mono text-[9px] text-[#555] tracking-widest mb-1">TOOL CALLS</p>
                                                    {ex.tool_calls.map((tc, j) => (
                                                        <div key={j} className="font-mono text-[10px] flex items-center gap-2 text-[#555]">
                                                            {tc.success ? <CheckCircle size={8} className="text-green-400" /> : <XCircle size={8} className="text-red-400" />}
                                                            {tc.tool}
                                                        </div>
                                                    ))}
                                                </div>
                                            )}
                                            {ex.sub_agents?.length > 0 && (
                                                <div>
                                                    <p className="font-mono text-[9px] text-[#555] tracking-widest mb-1">SUB-AGENTS</p>
                                                    {ex.sub_agents.map((sa, j) => (
                                                        <div key={j} className="font-mono text-[10px] flex items-center gap-2 text-[#555]">
                                                            {sa.success ? <CheckCircle size={8} className="text-green-400" /> : <XCircle size={8} className="text-red-400" />}
                                                            {sa.agent}: {String(sa.result || sa.error || "").slice(0, 80)}
                                                        </div>
                                                    ))}
                                                </div>
                                            )}
                                            <div className="font-mono text-[9px] text-[#333]">
                                                Model: {ex.model} | User: {ex.user_id} | {new Date(ex.created_at).toLocaleString()}
                                            </div>
                                        </div>
                                    </motion.div>
                                )}
                            </AnimatePresence>
                        </div>
                    </motion.div>
                ))}
                {executions.length === 0 && (
                    <div className="font-mono text-[#333] text-sm text-center py-16">// No executions yet. Send a chat message to generate runs.</div>
                )}
            </div>
        </div>
    );
}

// ─── Root ─────────────────────────────────────────────────────────
export default function App() {
    const [prelude, setPrelude] = useState(true);
    const [apiKey, setApiKey] = useState<string | null>(null);
    const [view, setView] = useState("dashboard");
    const [agents, setAgents] = useState<Agent[]>([]);
    const [executions, setExecutions] = useState<Execution[]>([]);
    const [tools, setTools] = useState<Tool[]>([]);
    const [events, setEvents] = useState<OrchestratorEvent[]>([]);
    const wsRef = useRef<WebSocket | null>(null);

    // Prelude
    useEffect(() => {
        const t = setTimeout(() => {
            setPrelude(false);
            const saved = localStorage.getItem("aikra_key");
            if (saved) setApiKey(saved);
        }, 2000);
        return () => clearTimeout(t);
    }, []);

    // Fetch all data
    const fetchAll = useCallback(async () => {
        if (!apiKey) return;
        try {
            const [a, e, t] = await Promise.all([
                apiFetch<Agent[]>("/admin/agents"),
                apiFetch<Execution[]>("/admin/executions?limit=100"),
                apiFetch<Tool[]>("/admin/tools"),
            ]);
            setAgents(a);
            setExecutions(e);
            setTools(t);
        } catch (err: unknown) {
            const msg = err instanceof Error ? err.message : String(err);
            // Auto-logout on invalid / expired key
            if (msg.includes("403") || msg.includes("401") || msg.includes("credentials") || msg.includes("Key")) {
                console.warn("Auth failed — clearing saved key");
                localStorage.removeItem("aikra_key");
                setApiKey(null);
            } else {
                console.error("Fetch error:", msg);
            }
        }
    }, [apiKey]);

    useEffect(() => {
        fetchAll();
    }, [fetchAll]);

    // WebSocket
    useEffect(() => {
        if (!apiKey) return;
        const ws = new WebSocket(`${API_BASE.replace("http", "ws")}/ws/events?key=${apiKey}`);
        wsRef.current = ws;
        ws.onmessage = e => {
            try {
                const ev: OrchestratorEvent = JSON.parse(e.data);
                if (ev.type !== "ping") {
                    setEvents(prev => [...prev.slice(-100), ev]);
                    if (["run_done", "agent_created", "agent_updated", "agent_deleted"].includes(ev.type)) {
                        fetchAll();
                    }
                }
            } catch { /* ignore */ }
        };
        ws.onclose = () => {
            // Auto-reconnect in 5s
            setTimeout(() => fetchAll(), 5000);
        };
        return () => ws.close();
    }, [apiKey, fetchAll]);

    const handleAuth = (key: string) => {
        const trimmed = key.trim();
        localStorage.setItem("aikra_key", trimmed);
        setApiKey(trimmed);
    };

    const handleLogout = () => {
        localStorage.removeItem("aikra_key");
        setApiKey(null);
        setAgents([]);
        setExecutions([]);
        setTools([]);
        wsRef.current?.close();
    };

    return (
        <div className="min-h-screen bg-[#050505] text-white">
            {/* Prelude */}
            <AnimatePresence>
                {prelude && (
                    <motion.div key="pre" initial={{ opacity: 1 }} exit={{ opacity: 0, transition: { duration: 0.6 } }}
                        className="fixed inset-0 z-50 bg-black flex items-center justify-center">
                        <motion.div initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ duration: 1.6, ease: "easeInOut" }}
                            className="w-64 h-[1px] bg-[#00D1FF]" style={{ boxShadow: "0 0 18px #00D1FF" }} />
                    </motion.div>
                )}
            </AnimatePresence>

            {/* Auth */}
            {!prelude && !apiKey && <AuthScreen onAuth={handleAuth} />}

            {/* App */}
            {apiKey && !prelude && (
                <div className="flex h-screen overflow-hidden">
                    <Sidebar view={view} onView={setView} onLogout={handleLogout} />
                    <main className="flex-1 overflow-y-auto">
                        <AnimatePresence mode="wait">
                            <motion.div key={view} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }}
                                transition={{ duration: 0.2 }} className="h-full">
                                {view === "dashboard" && <DashboardView agents={agents} executions={executions} events={events} />}
                                {view === "agents" && <AgentsView agents={agents} tools={tools} onRefresh={fetchAll} />}
                                {view === "pipelines" && <PipelinesView agents={agents} />}
                                {view === "chat" && <ChatView agents={agents} />}
                                {view === "executions" && <ExecutionsView executions={executions} onRefresh={fetchAll} />}
                            </motion.div>
                        </AnimatePresence>
                    </main>
                </div>
            )}
        </div>
    );
}
