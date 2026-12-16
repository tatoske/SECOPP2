import React, { useEffect, useState } from "react";
import { apiFetch, clearAuth, getToken, setAuth } from "./api";
import { FileText, Search, Package, Bell, Upload, LogOut, CheckCircle, AlertTriangle, XCircle } from "lucide-react";

type Doc = {
  id: number;
  original_filename: string;
  category: string;
  document_number: string | null;
  issue_date: string | null;
  expiration_date: string | null;
  status: string;
  ai_summary: string | null;
};

type SecopProcess = {
  process_id: string;
  entity_name: string;
  object_description: string;
  modality: string;
  estimated_value: number;
  unspsc_code: string | null;
  process_url: string;
  status: string;
};

type AlertItem = {
  id: number;
  title: string;
  message: string;
  alert_type: string;
  created_at: string;
};

export function App() {
  const [token, setTokenState] = useState<string | null>(getToken());
  const [tab, setTab] = useState<"vault" | "secop" | "tracked" | "alerts">("vault");
  const [isRegister, setIsRegister] = useState(false);

  // Auth form
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [nit, setNit] = useState("");
  const [fullName, setFullName] = useState("");
  const [authError, setAuthError] = useState("");

  // Data
  const [docs, setDocs] = useState<Doc[]>([]);
  const [uploading, setUploading] = useState(false);
  const [keywords, setKeywords] = useState("");
  const [unspsc, setUnspsc] = useState("");
  const [processes, setProcesses] = useState<SecopProcess[]>([]);
  const [searching, setSearching] = useState(false);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [checklist, setChecklist] = useState<any>(null);
  const [editingDoc, setEditingDoc] = useState<Doc | null>(null);
  const [editExpiration, setEditExpiration] = useState("");
  const [profiles, setProfiles] = useState<any[]>([]);
  const [profileName, setProfileName] = useState("");
  const [profileKeywords, setProfileKeywords] = useState("");
  const [profileUnspsc, setProfileUnspsc] = useState("");
  const [profileEmail, setProfileEmail] = useState("");
  const [tracked, setTracked] = useState<any[]>([]);
  const [aiProvider, setAiProvider] = useState("gemini");
  const [aiApiKey, setAiApiKey] = useState("");
  const [aiStatus, setAiStatus] = useState("");

  useEffect(() => {
    if (token) {
      loadDocs();
      loadAlerts();
      loadProfiles();
      loadTracked();
      apiFetch<{ ai_provider: string; masked_key: string }>("/auth/ai-config")
        .then((res) => {
          setAiProvider(res.ai_provider || "gemini");
          if (res.masked_key) setAiStatus(`Key actual: ${res.masked_key}`);
        })
        .catch(() => {});
      apiFetch<SecopProcess[]>("/secop/search").then(setProcesses).catch(() => {});
    }
  }, [token]);

  async function loadDocs() {
    const data = await apiFetch<Doc[]>("/documents");
    setDocs(data);
  }

  async function loadAlerts() {
    const data = await apiFetch<AlertItem[]>("/secop/alerts");
    setAlerts(data);
  }

  async function loadProfiles() {
    const data = await apiFetch<any[]>("/secop/profiles");
    setProfiles(data);
  }

  async function loadTracked() {
    const data = await apiFetch<any[]>("/secop/tracked");
    setTracked(data);
  }

  async function handleTrack(p: SecopProcess, trackingStatus: "interesado" | "postulado") {
    await apiFetch("/secop/track", {
      method: "POST",
      body: JSON.stringify({
        process_id: p.process_id,
        entity_name: p.entity_name,
        object_description: p.object_description,
        process_url: p.process_url,
        tracking_status: trackingStatus,
        last_secop_status: p.status,
      }),
    });
    await loadTracked();
  }

  async function handleSaveDocEdit(e: React.FormEvent) {
    e.preventDefault();
    if (!editingDoc) return;
    await apiFetch(`/documents/${editingDoc.id}`, {
      method: "PATCH",
      body: JSON.stringify({ expiration_date: editExpiration || null }),
    });
    setEditingDoc(null);
    await loadDocs();
  }

  async function handleCreateProfile(e: React.FormEvent) {
    e.preventDefault();
    await apiFetch("/secop/profiles", {
      method: "POST",
      body: JSON.stringify({
        name: profileName,
        keywords: profileKeywords,
        unspsc_codes: profileUnspsc,
        notify_email: profileEmail || null,
      }),
    });
    setProfileName("");
    setProfileKeywords("");
    setProfileUnspsc("");
    setProfileEmail("");
    await loadProfiles();
  }

  async function handleSaveAiConfig(e: React.FormEvent) {
    e.preventDefault();
    const res = await apiFetch<{ ai_provider: string; has_key: boolean }>("/auth/ai-config", {
      method: "PUT",
      body: JSON.stringify({ ai_provider: aiProvider, ai_api_key: aiApiKey }),
    });
    setAiApiKey("");
    setAiStatus(res.has_key ? `Guardada (${res.ai_provider})` : "Sin API Key");
  }

  async function handleAnalyzePliego(processId: string, file: File) {
    const form = new FormData();
    form.append("process_id", processId);
    form.append("file", file);
    const data = await apiFetch("/packages/analyze-pliego", { method: "POST", body: form });
    setChecklist(data);
  }

  async function handleAuth(e: React.FormEvent) {
    e.preventDefault();
    setAuthError("");
    try {
      const path = isRegister ? "/auth/register" : "/auth/login";
      const body = isRegister
        ? { company_name: companyName, nit, full_name: fullName, email, password }
        : { email, password };
      const res = await apiFetch<{ access_token: string; company_name: string; user_name: string }>(path, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setAuth(res.access_token, res.company_name, res.user_name);
      setTokenState(res.access_token);
    } catch (err: any) {
      setAuthError(err.message);
    }
  }

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    if (!e.target.files?.length) return;
    setUploading(true);
    try {
      const form = new FormData();
      Array.from(e.target.files).forEach((f) => form.append("files", f));
      await apiFetch("/documents/upload", { method: "POST", body: form });
      await loadDocs();
    } finally {
      setUploading(false);
    }
  }

  async function handleSearchSecop(e: React.FormEvent) {
    e.preventDefault();
    setSearching(true);
    try {
      const q = new URLSearchParams({ keywords, unspsc }).toString();
      const data = await apiFetch<SecopProcess[]>(`/secop/search?${q}`);
      setProcesses(data);
    } finally {
      setSearching(false);
    }
  }

  async function handleCheckPackage(processId: string) {
    const data = await apiFetch("/packages/check", {
      method: "POST",
      body: JSON.stringify({ process_id: processId }),
    });
    setChecklist(data);
  }

  async function handleDownloadZip(processId: string) {
    const res = await fetch("/api/packages/download-zip", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ process_id: processId }),
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `paquete_secop2_${processId}.zip`;
    a.click();
  }

  if (!token) {
    return (
      <div style={{ maxWidth: 420, margin: "80px auto", background: "#fff", padding: 32, borderRadius: 12, boxShadow: "0 4px 20px rgba(0,0,0,0.08)" }}>
        <h2 style={{ marginTop: 0 }}>SECOP II AI Assistant</h2>
        <p style={{ color: "#64748b", fontSize: 14 }}>Gestión documental inteligente y monitor de contratos</p>
        {authError && <div style={{ background: "#fee2e2", color: "#991b1b", padding: 10, borderRadius: 6, marginBottom: 12 }}>{authError}</div>}
        <form onSubmit={handleAuth} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {isRegister && (
            <>
              <input placeholder="Nombre de la empresa" value={companyName} onChange={(e) => setCompanyName(e.target.value)} required style={inputStyle} />
              <input placeholder="NIT" value={nit} onChange={(e) => setNit(e.target.value)} required style={inputStyle} />
              <input placeholder="Tu nombre completo" value={fullName} onChange={(e) => setFullName(e.target.value)} required style={inputStyle} />
            </>
          )}
          <input type="email" placeholder="Correo electrónico" value={email} onChange={(e) => setEmail(e.target.value)} required style={inputStyle} />
          <input type="password" placeholder="Contraseña" value={password} onChange={(e) => setPassword(e.target.value)} required style={inputStyle} />
          <button type="submit" style={btnPrimary}>{isRegister ? "Registrar Empresa" : "Iniciar Sesión"}</button>
        </form>
        <button onClick={() => setIsRegister(!isRegister)} style={{ marginTop: 14, background: "none", border: "none", color: "#2563eb", cursor: "pointer" }}>
          {isRegister ? "¿Ya tienes cuenta? Inicia sesión" : "¿Empresa nueva? Regístrate aquí"}
        </button>
      </div>
    );
  }

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header style={{ background: "#0f172a", color: "#fff", padding: "14px 24px", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <strong>SECOP II AI Assistant</strong>
          <span style={{ marginLeft: 12, fontSize: 13, color: "#94a3b8" }}>{localStorage.getItem("secop_company")}</span>
        </div>
        <button onClick={() => { clearAuth(); setTokenState(null); }} style={{ background: "transparent", border: "1px solid #334155", color: "#fff", padding: "6px 12px", borderRadius: 6, cursor: "pointer", display: "flex", alignItems: "center", gap: 6 }}>
          <LogOut size={16} /> Salir
        </button>
      </header>

      <nav style={{ background: "#fff", borderBottom: "1px solid #e2e8f0", padding: "0 24px", display: "flex", gap: 24 }}>
        <button onClick={() => setTab("vault")} style={tabStyle(tab === "vault")}><FileText size={16} /> Bóveda Documental ({docs.length})</button>
        <button onClick={() => setTab("secop")} style={tabStyle(tab === "secop")}><Search size={16} /> Monitor SECOP II</button>
        <button onClick={() => setTab("tracked")} style={tabStyle(tab === "tracked")}><Package size={16} /> Mis Seguimientos ({tracked.length})</button>
        <button onClick={() => setTab("alerts")} style={tabStyle(tab === "alerts")}><Bell size={16} /> Alertas ({alerts.length})</button>
      </nav>

      <main style={{ padding: "24px", maxWidth: 1140, margin: "0 auto", width: "100%", boxSizing: "border-box" }}>
        <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 12, marginBottom: 24 }}>
          <KpiCard label="Documentos Vigentes" value={docs.filter((d) => d.status === "vigente").length} accent="#16a34a" />
          <KpiCard label="Por Vencer / Vencidos" value={docs.filter((d) => d.status === "por_vencer" || d.status === "vencido").length} accent="#dc2626" />
          <KpiCard
            label="Bóveda Base Lista"
            value={`${Math.round((["RUT", "Camara de Comercio", "Cedula Representante Legal", "RUP", "Seguridad Social / Parafiscales", "Estados Financieros"].filter((c) => docs.some((d) => d.category === c)).length / 6) * 100)}%`}
            accent="#2563eb"
          />
          <KpiCard label="En Seguimiento" value={tracked.length} sub={`${tracked.filter((t) => t.tracking_status === "postulado").length} postuladas`} accent="#0f172a" />
        </section>
        {tab === "vault" && (
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
              <h3 style={{ margin: 0 }}>Documentos Habilitantes</h3>
              <label style={{ ...btnPrimary, cursor: "pointer", display: "inline-flex", alignItems: "center", gap: 8 }}>
                <Upload size={16} /> {uploading ? "Analizando con IA..." : "Subir Documentos"}
                <input type="file" multiple accept=".pdf,.png,.jpg,.jpeg" onChange={handleUpload} hidden />
              </label>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))", gap: 10, marginBottom: 16 }}>
              {["RUT", "Camara de Comercio", "Cedula Representante Legal", "RUP", "Seguridad Social / Parafiscales", "Estados Financieros"].map((cat) => {
                const found = docs.find((d) => d.category === cat);
                return (
                  <div key={cat} style={{ background: "#fff", border: `1px solid ${found ? "#86efac" : "#e2e8f0"}`, borderRadius: 8, padding: 10, fontSize: 12 }}>
                    <div style={{ fontWeight: 600 }}>{cat}</div>
                    <div style={{ color: found ? "#15803d" : "#64748b", marginTop: 4 }}>{found ? `Precargado (${found.status})` : "Pendiente por cargar"}</div>
                  </div>
                );
              })}
            </div>
            <div style={{ background: "#fff", borderRadius: 8, border: "1px solid #e2e8f0", overflow: "hidden" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 14 }}>
                <thead style={{ background: "#f1f5f9", textAlign: "left" }}>
                  <tr>
                    <th style={thStyle}>Archivo</th>
                    <th style={thStyle}>Categoría IA</th>
                    <th style={thStyle}>Vencimiento</th>
                    <th style={thStyle}>Estado</th>
                    <th style={thStyle}>Acciones</th>
                  </tr>
                </thead>
                <tbody>
                  {docs.map((d) => (
                    <tr key={d.id} style={{ borderTop: "1px solid #e2e8f0" }}>
                      <td style={tdStyle}>{d.original_filename}</td>
                      <td style={tdStyle}>{d.category}</td>
                      <td style={tdStyle}>{d.expiration_date || "Sin fecha"}</td>
                      <td style={tdStyle}>
                        <StatusBadge status={d.status} />
                      </td>
                      <td style={tdStyle}>
                        <button
                          onClick={() => {
                            setEditingDoc(d);
                            setEditExpiration(d.expiration_date || "");
                          }}
                          style={{ background: "none", border: "1px solid #cbd5e1", borderRadius: 4, padding: "4px 8px", cursor: "pointer", fontSize: 12 }}
                        >
                          Editar fecha
                        </button>
                      </td>
                    </tr>
                  ))}
                  {docs.length === 0 && (
                    <tr><td colSpan={5} style={{ padding: 24, textAlign: "center", color: "#64748b" }}>Sube tu RUT, Cámara de Comercio o RUP para clasificarlos automáticamente.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
            {editingDoc && (
              <form onSubmit={handleSaveDocEdit} style={{ marginTop: 16, background: "#fff", padding: 16, borderRadius: 8, border: "1px solid #cbd5e1", display: "flex", gap: 12, alignItems: "center" }}>
                <span style={{ fontSize: 14 }}>Vencimiento para <strong>{editingDoc.original_filename}</strong>:</span>
                <input type="date" value={editExpiration} onChange={(e) => setEditExpiration(e.target.value)} style={inputStyle} />
                <button type="submit" style={btnPrimary}>Guardar</button>
                <button type="button" onClick={() => setEditingDoc(null)} style={{ background: "none", border: "none", cursor: "pointer", color: "#64748b" }}>Cancelar</button>
              </form>
            )}
          </div>
        )}

        {tab === "secop" && (
          <div>
            <div style={{ background: "#fff", padding: 16, borderRadius: 8, border: "1px solid #e2e8f0", marginBottom: 16 }}>
              <h4 style={{ marginTop: 0, marginBottom: 10 }}>Configuración de IA (Tu API Key)</h4>
              <form onSubmit={handleSaveAiConfig} style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                <select value={aiProvider} onChange={(e) => setAiProvider(e.target.value)} style={inputStyle}>
                  <option value="gemini">Google Gemini</option>
                  <option value="openai">OpenAI (GPT)</option>
                  <option value="anthropic">Anthropic (Claude)</option>
                  <option value="openrouter">OpenRouter</option>
                </select>
                <input
                  type="password"
                  placeholder="Pega tu API Key aquí"
                  value={aiApiKey}
                  onChange={(e) => setAiApiKey(e.target.value)}
                  style={{ ...inputStyle, flex: 1, minWidth: 220 }}
                />
                <button type="submit" style={btnPrimary}>Guardar API Key</button>
                {aiStatus && <span style={{ fontSize: 12, color: "#15803d" }}>{aiStatus}</span>}
              </form>
            </div>
            <div style={{ background: "#fff", padding: 16, borderRadius: 8, border: "1px solid #e2e8f0", marginBottom: 20 }}>
              <h4 style={{ marginTop: 0, marginBottom: 10 }}>Perfiles de Vigilancia Automática ({profiles.length})</h4>
              <form onSubmit={handleCreateProfile} style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <input placeholder="Nombre perfil" value={profileName} onChange={(e) => setProfileName(e.target.value)} required style={inputStyle} />
                <input placeholder="Palabras clave" value={profileKeywords} onChange={(e) => setProfileKeywords(e.target.value)} style={inputStyle} />
                <input placeholder="UNSPSC" value={profileUnspsc} onChange={(e) => setProfileUnspsc(e.target.value)} style={inputStyle} />
                <input placeholder="Email alertas" value={profileEmail} onChange={(e) => setProfileEmail(e.target.value)} style={inputStyle} />
                <button type="submit" style={btnPrimary}>Guardar Perfil</button>
              </form>
            </div>
            <h3 style={{ marginTop: 0 }}>Contratos Disponibles en SECOP II</h3>
            <form onSubmit={handleSearchSecop} style={{ display: "flex", gap: 12, marginBottom: 20 }}>
              <input placeholder="Palabras clave (ej: software, interventoría)" value={keywords} onChange={(e) => setKeywords(e.target.value)} style={{ ...inputStyle, flex: 2 }} />
              <input placeholder="Códigos UNSPSC (ej: 4323, 8111)" value={unspsc} onChange={(e) => setUnspsc(e.target.value)} style={{ ...inputStyle, flex: 1 }} />
              <button type="submit" style={btnPrimary} disabled={searching}>{searching ? "Buscando..." : "Buscar"}</button>
            </form>

            {checklist && (
              <div style={{ background: "#eff6ff", border: "1px solid #bfdbfe", padding: 16, borderRadius: 8, marginBottom: 20 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <strong>Checklist Proceso {checklist.process_id}: {checklist.ready_count}/{checklist.total_required} listos</strong>
                  <button onClick={() => handleDownloadZip(checklist.process_id)} style={btnPrimary}>Descargar ZIP Organizado</button>
                </div>
                <ul style={{ marginTop: 10, paddingLeft: 20, fontSize: 13 }}>
                  {checklist.checklist.map((c: any) => (
                    <li key={c.category}>{c.category}: <strong>{c.status}</strong> {c.filename ? `(${c.filename})` : ""}</li>
                  ))}
                </ul>
              </div>
            )}

            <div style={{ display: "flex", gap: 12, fontSize: 12, marginBottom: 14, color: "#475569" }}>
              <span><strong style={{ color: "#15803d" }}>● Verde:</strong> Listo para postularme ahora</span>
              <span><strong style={{ color: "#a16207" }}>● Amarillo:</strong> Posible (ajustar docs o consorcio)</span>
              <span><strong style={{ color: "#64748b" }}>● Gris:</strong> No viable actualmente</span>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {processes.map((p) => {
                const eligibility = evaluateProcessEligibility(p, docs, profiles);
                return (
                <div key={p.process_id} style={{ background: eligibility.bg, padding: 16, borderRadius: 8, border: `1.5px solid ${eligibility.border}`, opacity: eligibility.level === "gray" ? 0.72 : 1 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}>
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
                        <span style={{ fontSize: 11, fontWeight: 700, padding: "2px 8px", borderRadius: 999, background: eligibility.badgeBg, color: eligibility.badgeColor }}>
                          {eligibility.label}
                        </span>
                        <span style={{ fontSize: 12, color: "#64748b" }}>{p.entity_name} · {p.modality} · {p.status}</span>
                      </div>
                      <div style={{ fontWeight: 600, margin: "4px 0" }}>{p.object_description}</div>
                      <div style={{ fontSize: 13, color: "#0f172a" }}>Cuantía: ${p.estimated_value.toLocaleString("es-CO")} · ID: {p.process_id}</div>
                    </div>
                    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                      <button onClick={() => handleCheckPackage(p.process_id)} style={{ ...btnPrimary, display: "flex", alignItems: "center", gap: 6, whiteSpace: "nowrap" }}>
                        <Package size={16} /> Preparar Paquete
                      </button>
                      <label style={{ fontSize: 12, color: "#2563eb", cursor: "pointer", textAlign: "center" }}>
                        Analizar Pliego (PDF)
                        <input
                          type="file"
                          accept=".pdf"
                          hidden
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            if (f) handleAnalyzePliego(p.process_id, f);
                          }}
                        />
                      </label>
                      <div style={{ display: "flex", gap: 4 }}>
                        <button onClick={() => handleTrack(p, "interesado")} style={{ flex: 1, fontSize: 11, padding: "4px 6px", borderRadius: 4, border: "1px solid #cbd5e1", background: "#fff", cursor: "pointer" }}>Seguir</button>
                        <button onClick={() => handleTrack(p, "postulado")} style={{ flex: 1, fontSize: 11, padding: "4px 6px", borderRadius: 4, border: "1px solid #16a34a", color: "#15803d", background: "#f0fdf4", cursor: "pointer" }}>Me postulé</button>
                      </div>
                    </div>
                  </div>
                </div>
                );
              })}
            </div>
          </div>
        )}

        {tab === "tracked" && (
          <div>
            <h3 style={{ marginTop: 0 }}>Licitaciones en Seguimiento y Postulaciones</h3>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {tracked.map((t) => (
                <div key={t.id} style={{ background: "#fff", padding: 16, borderRadius: 8, border: "1px solid #e2e8f0" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <strong>{t.entity_name}</strong>
                    <span style={{ fontSize: 12, padding: "2px 8px", borderRadius: 999, background: t.tracking_status === "postulado" ? "#dcfce7" : "#eff6ff", color: t.tracking_status === "postulado" ? "#166534" : "#1d4ed8", fontWeight: 600 }}>
                      {t.tracking_status === "postulado" ? "Postulado" : "En seguimiento"}
                    </span>
                  </div>
                  <p style={{ margin: "6px 0", fontSize: 14 }}>{t.object_description}</p>
                  <div style={{ fontSize: 12, color: "#64748b" }}>
                    ID: {t.process_id} · Estado SECOP II: <strong>{t.last_secop_status || "Sin dato"}</strong>
                    {t.process_url && (
                      <> · <a href={t.process_url} target="_blank" rel="noreferrer" style={{ color: "#2563eb" }}>Abrir en SECOP II</a></>
                    )}
                  </div>
                </div>
              ))}
              {tracked.length === 0 && <p style={{ color: "#64748b" }}>Aún no sigues ninguna licitación. Usa "Seguir" o "Me postulé" en Monitor SECOP II.</p>}
            </div>
          </div>
        )}

        {tab === "alerts" && (
          <div>
            <h3 style={{ marginTop: 0 }}>Alertas de Vencimiento y SECOP II</h3>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {alerts.map((a) => (
                <div key={a.id} style={{ background: "#fff", padding: 14, borderRadius: 8, border: "1px solid #e2e8f0" }}>
                  <strong>{a.title}</strong>
                  <p style={{ margin: "4px 0 0", fontSize: 14, color: "#475569" }}>{a.message}</p>
                </div>
              ))}
              {alerts.length === 0 && <p style={{ color: "#64748b" }}>No hay alertas pendientes.</p>}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

function evaluateProcessEligibility(p: SecopProcess, docs: Doc[], profiles: any[]) {
  const validDocsCount = docs.filter((d) => d.status === "vigente" || d.status === "sin_fecha").length;
  const text = `${p.object_description} ${p.unspsc_code || ""}`.toLowerCase();

  const hasProfileMatch =
    profiles.length === 0 ||
    profiles.some((prof) => {
      const kws = String(prof.keywords || "").split(",").map((k) => k.trim().toLowerCase()).filter(Boolean);
      const codes = String(prof.unspsc_codes || "").split(",").map((c) => c.trim().toLowerCase()).filter(Boolean);
      return kws.some((k) => text.includes(k)) || codes.some((c) => text.includes(c));
    });

  if (!hasProfileMatch || validDocsCount === 0) {
    return {
      level: "gray",
      label: "No viable",
      bg: "#f8fafc",
      border: "#cbd5e1",
      badgeBg: "#e2e8f0",
      badgeColor: "#475569",
    };
  }

  if (p.status === "Publicado" && validDocsCount >= 4) {
    return {
      level: "green",
      label: "Postulable ahora",
      bg: "#f0fdf4",
      border: "#16a34a",
      badgeBg: "#dcfce7",
      badgeColor: "#166534",
    };
  }

  return {
    level: "yellow",
    label: "Posible (ajustar / consorcio)",
    bg: "#fefce8",
    border: "#ca8a04",
    badgeBg: "#fef08a",
    badgeColor: "#854d0e",
  };
}

function KpiCard({ label, value, sub, accent }: { label: string; value: string | number; sub?: string; accent: string }) {
  return (
    <div style={{ background: "#fff", border: "1px solid #e2e8f0", borderRadius: 10, padding: "14px 16px" }}>
      <div style={{ fontSize: 12, color: "#64748b", fontWeight: 500 }}>{label}</div>
      <div style={{ fontSize: 24, fontWeight: 700, color: accent, marginTop: 4 }}>{value}</div>
      {sub && <div style={{ fontSize: 11, color: "#94a3b8", marginTop: 2 }}>{sub}</div>}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  if (status === "vigente") return <span style={{ color: "#15803d", display: "inline-flex", alignItems: "center", gap: 4 }}><CheckCircle size={14} /> Vigente</span>;
  if (status === "por_vencer") return <span style={{ color: "#b45309", display: "inline-flex", alignItems: "center", gap: 4 }}><AlertTriangle size={14} /> Por vencer</span>;
  if (status === "vencido") return <span style={{ color: "#b91c1c", display: "inline-flex", alignItems: "center", gap: 4 }}><XCircle size={14} /> Vencido</span>;
  return <span style={{ color: "#64748b" }}>Sin fecha</span>;
}

const inputStyle: React.CSSProperties = { padding: "10px 12px", borderRadius: 6, border: "1px solid #cbd5e1", fontSize: 14 };
const btnPrimary: React.CSSProperties = { background: "#2563eb", color: "#fff", border: "none", padding: "10px 16px", borderRadius: 6, fontWeight: 600, cursor: "pointer" };
const thStyle: React.CSSProperties = { padding: "10px 14px", fontSize: 13, color: "#475569" };
const tdStyle: React.CSSProperties = { padding: "10px 14px" };
const tabStyle = (active: boolean): React.CSSProperties => ({
  background: "none",
  border: "none",
  borderBottom: active ? "2px solid #2563eb" : "2px solid transparent",
  padding: "14px 4px",
  fontWeight: active ? 600 : 400,
  color: active ? "#2563eb" : "#475569",
  cursor: "pointer",
  display: "flex",
  alignItems: "center",
  gap: 6,
});
