"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import type { DragEvent } from "react";

type Page = "home" | "sources" | "history";
type Theme = "light" | "dark";
type SourceStatus = "Uploaded" | "Extracting" | "Cleaning" | "Indexing" | "Ready" | "Failed";
type UploadStage = "idle" | "selected" | "uploading" | "cleaning" | "ready";

type Source = {
  id: string;
  name: string;
  kind: string;
  language: string;
  status: SourceStatus;
  updatedAt: string;
  progress: number;
  statusDetail: string | null;
  chunkCount: number | null;
  cleanedDownloadUrl: string | null;
};

type SourceDetail = Source & {
  processingError: string | null;
  cleanedPreview: string | null;
  storedReference: string | null;
};

type HistoryItem = {
  id: string;
  question: string;
  answerLanguage: string;
  source: string;
  createdAt: string;
};

type ChatMessage = {
  role: "user" | "assistant";
  text: string;
  meta?: string;
};

type AuthUser = {
  id: string;
  email: string;
  created_at: string;
};

type ApiSource = {
  id: string;
  name: string;
  kind: string;
  language: string;
  status: SourceStatus;
  updated_at: string;
  progress?: number;
  status_detail?: string | null;
  chunk_count?: number | null;
  cleaned_download_url: string | null;
};

type ApiSourceDetail = ApiSource & {
  processing_error?: string | null;
  cleaned_preview?: string | null;
  stored_reference?: string | null;
};

type ApiHistory = {
  id: string;
  question: string;
  answer_language: string;
  source: string;
  created_at: string;
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8001";

const initialMessages: ChatMessage[] = [
  {
    role: "assistant",
    text: "Hi, upload a file and ask me anything from it."
  },
  {
    role: "assistant",
    text: "I can search documents in another language and reply in your selected language."
  }
];

const demoCredentials = {
  email: "demo@linguavault.local",
  password: "demo12345"
};

const activeStatuses: SourceStatus[] = ["Uploaded", "Extracting", "Cleaning", "Indexing"];

function mapSource(source: ApiSource): Source {
  return {
    id: source.id,
    name: source.name,
    kind: source.kind,
    language: source.language,
    status: source.status,
    updatedAt: source.updated_at,
    progress: source.progress ?? 0,
    statusDetail: source.status_detail ?? null,
    chunkCount: source.chunk_count ?? null,
    cleanedDownloadUrl: source.cleaned_download_url
  };
}

function mapSourceDetail(source: ApiSourceDetail): SourceDetail {
  return {
    ...mapSource(source),
    processingError: source.processing_error ?? null,
    cleanedPreview: source.cleaned_preview ?? null,
    storedReference: source.stored_reference ?? null
  };
}

function mapHistory(item: ApiHistory): HistoryItem {
  return {
    id: item.id,
    question: item.question,
    answerLanguage: item.answer_language,
    source: item.source,
    createdAt: item.created_at
  };
}

function formatDateLabel(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit"
  }).format(date);
}

function summarizeCitations(citations: string[]): string {
  const sourceNames = Array.from(
    new Set(
      citations
        .map((item) => item.split(" · ")[0]?.trim())
        .filter(Boolean)
    )
  );
  if (sourceNames.length === 0) return "";
  if (sourceNames.length === 1) return `Source: ${sourceNames[0]}`;
  return `Sources: ${sourceNames.slice(0, 2).join(", ")}${sourceNames.length > 2 ? "..." : ""}`;
}

function isSourceReady(status: SourceStatus): boolean {
  return status === "Ready";
}

function sourceStatusClass(status: SourceStatus): string {
  return status.toLowerCase();
}

function mapSourceStatusToUploadStage(status: SourceStatus): UploadStage {
  if (status === "Ready") return "ready";
  if (status === "Failed") return "selected";
  if (status === "Uploaded" || status === "Extracting") return "uploading";
  return "cleaning";
}

function Icon({
  name,
  label
}: {
  name:
    | "upload"
    | "link"
    | "moon"
    | "sun"
    | "spark"
    | "send"
    | "chat"
    | "file"
    | "history"
    | "clean"
    | "check"
    | "download"
    | "refresh";
  label: string;
}) {
  const paths = {
    upload: (
      <>
        <path d="M12 16V4" />
        <path d="m7 9 5-5 5 5" />
        <path d="M5 20h14" />
      </>
    ),
    link: (
      <>
        <path d="M10 13a5 5 0 0 0 7.1.1l2-2a5 5 0 0 0-7.1-7.1l-1 1" />
        <path d="M14 11a5 5 0 0 0-7.1-.1l-2 2a5 5 0 0 0 7.1 7.1l1-1" />
      </>
    ),
    moon: (
      <>
        <path d="M20 14.5A7.8 7.8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z" />
      </>
    ),
    sun: (
      <>
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2" />
        <path d="M12 20v2" />
        <path d="m4.9 4.9 1.4 1.4" />
        <path d="m17.7 17.7 1.4 1.4" />
        <path d="M2 12h2" />
        <path d="M20 12h2" />
        <path d="m4.9 19.1 1.4-1.4" />
        <path d="m17.7 6.3 1.4-1.4" />
      </>
    ),
    spark: (
      <>
        <path d="M12 3v4" />
        <path d="M12 17v4" />
        <path d="M3 12h4" />
        <path d="M17 12h4" />
        <path d="m6 6 3 3" />
        <path d="m15 15 3 3" />
        <path d="m18 6-3 3" />
        <path d="m9 15-3 3" />
      </>
    ),
    send: (
      <>
        <path d="M22 2 11 13" />
        <path d="m22 2-7 20-4-9-9-4z" />
      </>
    ),
    chat: (
      <>
        <path d="M5 6.5A3.5 3.5 0 0 1 8.5 3h7A3.5 3.5 0 0 1 19 6.5v5A3.5 3.5 0 0 1 15.5 15H12l-4.5 4v-4A3.5 3.5 0 0 1 4 11.5z" />
      </>
    ),
    file: (
      <>
        <path d="M7 3h7l4 4v14H7z" />
        <path d="M14 3v5h4" />
        <path d="M10 13h5" />
        <path d="M10 17h5" />
      </>
    ),
    history: (
      <>
        <path d="M4 12a8 8 0 1 0 2.4-5.7" />
        <path d="M4 5v5h5" />
        <path d="M12 8v5l3 2" />
      </>
    ),
    clean: (
      <>
        <path d="M4 6h16" />
        <path d="M7 12h10" />
        <path d="M10 18h4" />
      </>
    ),
    check: (
      <>
        <path d="m5 12 4 4L19 6" />
      </>
    ),
    download: (
      <>
        <path d="M12 3v12" />
        <path d="m7 10 5 5 5-5" />
        <path d="M5 21h14" />
      </>
    ),
    refresh: (
      <>
        <path d="M21 12a9 9 0 1 1-2.64-6.36" />
        <path d="M21 3v6h-6" />
      </>
    )
  };

  return (
    <svg aria-label={label} role="img" viewBox="0 0 24 24">
      {paths[name]}
    </svg>
  );
}

function renderInlineText(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={index}>{part.slice(2, -2)}</strong>;
    }
    return <span key={index}>{part}</span>;
  });
}

function ChatRichText({ text }: { text: string }) {
  const lines = text.split("\n").map((line) => line.trim()).filter(Boolean);
  const bulletLines = lines.filter((line) => /^[-*•]\s+/.test(line));

  if (lines.length > 1 && bulletLines.length >= Math.max(1, lines.length - 1)) {
    return (
      <ul className="chat-rich-list">
        {lines.map((line, index) => (
          <li key={index}>{renderInlineText(line.replace(/^[-*•]\s+/, ""))}</li>
        ))}
      </ul>
    );
  }

  return (
    <div className="chat-rich-text">
      {lines.map((line, index) => {
        if (/^[-*•]\s+/.test(line)) {
          return (
            <div key={index} className="chat-rich-row">
              <span className="chat-rich-bullet" aria-hidden="true">
                •
              </span>
              <span>{renderInlineText(line.replace(/^[-*•]\s+/, ""))}</span>
            </div>
          );
        }
        return (
          <p key={index}>
            {renderInlineText(line)}
          </p>
        );
      })}
    </div>
  );
}

function CursorTrail() {
  const [points, setPoints] = useState(
    Array.from({ length: 8 }, () => ({ x: -20, y: -20 }))
  );

  useEffect(() => {
    const handleMouseMove = (event: MouseEvent) => {
      const point = { x: event.clientX, y: event.clientY };
      setPoints((current) => [point, ...current.slice(0, 7)]);
    };

    window.addEventListener("mousemove", handleMouseMove);
    return () => window.removeEventListener("mousemove", handleMouseMove);
  }, []);

  return (
    <div className="cursor-trail" aria-hidden="true">
      {points.map((point, index) => (
        <span
          key={index}
          style={{
            transform: `translate(${point.x}px, ${point.y}px) scale(${1 - index * 0.08})`,
            opacity: Math.max(0.12, 0.6 - index * 0.06)
          }}
        />
      ))}
    </div>
  );
}

export function LinguaVaultApp({ initialPage = "home" }: { initialPage?: Page }) {
  const router = useRouter();
  const [page, setPage] = useState<Page>(initialPage);
  const [theme, setTheme] = useState<Theme>("light");
  const [chatOpen, setChatOpen] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "signup">("login");
  const [authEmail, setAuthEmail] = useState(demoCredentials.email);
  const [authPassword, setAuthPassword] = useState(demoCredentials.password);
  const [authToken, setAuthToken] = useState("");
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(null);
  const [authError, setAuthError] = useState("");
  const [authBusy, setAuthBusy] = useState(false);
  const [authReady, setAuthReady] = useState(false);
  const [inputMode, setInputMode] = useState<"file" | "link">("file");
  const [language, setLanguage] = useState("Same as user");
  const [selectedFileName, setSelectedFileName] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadStage, setUploadStage] = useState<UploadStage>("idle");
  const [uploadProgress, setUploadProgress] = useState(0);
  const [isDragging, setIsDragging] = useState(false);
  const [webUrl, setWebUrl] = useState("");
  const [sources, setSources] = useState<Source[]>([]);
  const [selectedSourceId, setSelectedSourceId] = useState("");
  const [selectedSourceDetail, setSelectedSourceDetail] = useState<SourceDetail | null>(null);
  const [loadingSourceDetail, setLoadingSourceDetail] = useState(false);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>(initialMessages);
  const [chatQuestion, setChatQuestion] = useState("");
  const [loadingSources, setLoadingSources] = useState(true);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [uploadMessage, setUploadMessage] = useState("Choose a file or add a webpage to begin.");
  const [chatError, setChatError] = useState("");
  const [isSendingChat, setIsSendingChat] = useState(false);
  const [isClearingHistory, setIsClearingHistory] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const isDark = theme === "dark";
  const uploadLabel =
    uploadStage === "idle"
      ? "Waiting for file"
      : uploadStage === "selected"
        ? "Ready to upload"
        : uploadStage === "uploading"
          ? "Uploading"
          : uploadStage === "cleaning"
            ? "Cleaning document"
            : "Ready to chat";

  const navigateToPage = useCallback(
    (nextPage: Page) => {
      setPage(nextPage);
      router.push(nextPage === "home" ? "/" : `/${nextPage}`);
    },
    [router]
  );

  const clearAuthState = useCallback(() => {
    window.localStorage.removeItem("linguavault-token");
    setAuthToken("");
    setCurrentUser(null);
    setSources([]);
    setSelectedSourceId("");
    setSelectedSourceDetail(null);
    setHistory([]);
    setChatMessages(initialMessages);
  }, []);

  const loadCurrentUser = useCallback(
    async (token: string) => {
      try {
        const response = await fetch(`${API_BASE_URL}/auth/me`, {
          headers: { Authorization: `Bearer ${token}` },
          cache: "no-store"
        });
        if (!response.ok) throw new Error("Auth failed");
        const payload: AuthUser = await response.json();
        setCurrentUser(payload);
        setAuthToken(token);
      } catch {
        clearAuthState();
      } finally {
        setAuthReady(true);
      }
    },
    [clearAuthState]
  );

  const fetchWithAuth = useCallback(
    async (input: string, init: RequestInit = {}) => {
      if (!authToken) throw new Error("Authentication required");

      const headers = new Headers(init.headers);
      headers.set("Authorization", `Bearer ${authToken}`);

      const response = await fetch(input, {
        ...init,
        headers
      });

      if (response.status === 401) {
        clearAuthState();
        setAuthOpen(true);
        throw new Error("Authentication required");
      }

      return response;
    },
    [authToken, clearAuthState]
  );

  const loadSources = useCallback(async (tokenOverride?: string) => {
    const token = tokenOverride ?? authToken;
    if (!token) {
      setSources([]);
      setSelectedSourceId("");
      setSelectedSourceDetail(null);
      setLoadingSources(false);
      return;
    }
    setLoadingSources(true);
    try {
      const response = await fetch(`${API_BASE_URL}/sources`, {
        cache: "no-store",
        headers: { Authorization: `Bearer ${token}` }
      });
      if (response.status === 401) {
        clearAuthState();
        setAuthOpen(true);
        throw new Error("Authentication required");
      }
      if (!response.ok) throw new Error("Could not load sources");
      const payload: { items: ApiSource[] } = await response.json();
      const items = payload.items.map(mapSource);
      setSources(items);
      if (!selectedSourceId && items[0]) {
        setSelectedSourceId(items[0].id);
      }
      if (selectedSourceId && !items.some((item) => item.id === selectedSourceId)) {
        setSelectedSourceId(items[0]?.id ?? "");
        setSelectedSourceDetail(null);
      }
    } catch {
      setUploadMessage("The backend is not reachable right now. Start the API server and refresh.");
    } finally {
      setLoadingSources(false);
    }
  }, [authToken, clearAuthState, selectedSourceId]);

  const loadSourceDetail = useCallback(
    async (sourceId: string, tokenOverride?: string) => {
      const token = tokenOverride ?? authToken;
      if (!token || !sourceId) {
        setSelectedSourceDetail(null);
        return;
      }

      setLoadingSourceDetail(true);
      try {
        const response = await fetch(`${API_BASE_URL}/sources/${sourceId}`, {
          cache: "no-store",
          headers: { Authorization: `Bearer ${token}` }
        });
        if (response.status === 401) {
          clearAuthState();
          setAuthOpen(true);
          throw new Error("Authentication required");
        }
        if (!response.ok) throw new Error("Could not load source detail");
        const payload: { source: ApiSourceDetail } = await response.json();
        setSelectedSourceDetail(mapSourceDetail(payload.source));
      } finally {
        setLoadingSourceDetail(false);
      }
    },
    [authToken, clearAuthState]
  );

  const loadHistory = useCallback(async (tokenOverride?: string) => {
    const token = tokenOverride ?? authToken;
    if (!token) {
      setHistory([]);
      setLoadingHistory(false);
      return;
    }
    setLoadingHistory(true);
    try {
      const response = await fetch(`${API_BASE_URL}/history`, {
        cache: "no-store",
        headers: { Authorization: `Bearer ${token}` }
      });
      if (response.status === 401) {
        clearAuthState();
        setAuthOpen(true);
        throw new Error("Authentication required");
      }
      if (!response.ok) throw new Error("Could not load history");
      const payload: { items: ApiHistory[] } = await response.json();
      setHistory(payload.items.map(mapHistory));
    } finally {
      setLoadingHistory(false);
    }
  }, [authToken, clearAuthState]);

  useEffect(() => {
    const savedTheme = window.localStorage.getItem("linguavault-theme");
    const savedToken = window.localStorage.getItem("linguavault-token");
    let frame = 0;

    frame = window.requestAnimationFrame(() => {
      if (savedTheme === "light" || savedTheme === "dark") {
        setTheme(savedTheme);
      }
      if (savedToken) {
        void loadCurrentUser(savedToken);
      } else {
        setAuthReady(true);
      }
    });

    return () => {
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, [loadCurrentUser]);

  useEffect(() => {
    window.localStorage.setItem("linguavault-theme", theme);
  }, [theme]);

  useEffect(() => {
    if (!authReady || !currentUser) return;
    let frame = 0;
    frame = window.requestAnimationFrame(() => {
      void Promise.all([loadSources(), loadHistory()]);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [authReady, currentUser, loadHistory, loadSources]);

  useEffect(() => {
    if (!authReady || !currentUser || !selectedSourceId) return;
    const frame = window.requestAnimationFrame(() => {
      void loadSourceDetail(selectedSourceId);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [authReady, currentUser, selectedSourceId, loadSourceDetail]);

  useEffect(() => {
    if (!currentUser || sources.length === 0) return;
    if (!sources.some((source) => activeStatuses.includes(source.status))) return;

    const interval = window.setInterval(() => {
      void loadSources();
      if (selectedSourceId) {
        void loadSourceDetail(selectedSourceId);
      }
    }, 2500);

    return () => window.clearInterval(interval);
  }, [currentUser, loadSourceDetail, loadSources, selectedSourceId, sources]);

  const ensureAuthenticated = () => {
    if (currentUser) return true;
    setAuthOpen(true);
    return false;
  };

  const startProgressAnimation = () => {
    setUploadStage("uploading");
    setUploadProgress(12);
    window.setTimeout(() => setUploadProgress(34), 180);
    window.setTimeout(() => setUploadProgress(58), 420);
    window.setTimeout(() => {
      setUploadStage("cleaning");
      setUploadProgress(82);
    }, 700);
  };

  const finishUploadAnimation = (stage: UploadStage) => {
    setUploadStage(stage);
    setUploadProgress(100);
  };

  const handleFileChange = (file?: File) => {
    if (!file) return;
    setSelectedFile(file);
    setSelectedFileName(file.name);
    setUploadStage("selected");
    setUploadProgress(0);
    setUploadMessage("File selected. Start upload when you are ready.");
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    handleFileChange(event.dataTransfer.files[0]);
  };

  const startUpload = async () => {
    if (!ensureAuthenticated()) return;
    if (!selectedFile) return;

    startProgressAnimation();
    setUploadMessage("Uploading file and preparing cleaned text...");

    try {
      const formData = new FormData();
      formData.append("file", selectedFile);
      formData.append("language", language);

      const response = await fetchWithAuth(`${API_BASE_URL}/sources/upload`, {
        method: "POST",
        body: formData
      });

      if (!response.ok) throw new Error("Upload failed");

      const payload: { source: ApiSource; message: string } = await response.json();
      finishUploadAnimation(mapSourceStatusToUploadStage(payload.source.status));
      setUploadMessage(payload.message);
      setSelectedFileName(payload.source.name);
      setSelectedFile(null);
      setSelectedSourceId(payload.source.id);
      if (fileInputRef.current) fileInputRef.current.value = "";
      await loadSources();
      await loadSourceDetail(payload.source.id);
      navigateToPage("sources");
    } catch {
      setUploadStage("selected");
      setUploadProgress(0);
      setUploadMessage("Upload failed. Make sure the backend server is running and the API URL is correct.");
    }
  };

  const addWebpage = async () => {
    if (!ensureAuthenticated()) return;
    if (!webUrl.trim()) return;

    setSelectedFileName(webUrl.replace(/^https?:\/\//, ""));
    startProgressAnimation();
    setUploadMessage("Saving webpage source...");

    try {
      const response = await fetchWithAuth(`${API_BASE_URL}/sources/web`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: webUrl, language })
      });

      if (!response.ok) throw new Error("Could not add webpage");

      const payload: { source: ApiSource; message: string } = await response.json();
      finishUploadAnimation(mapSourceStatusToUploadStage(payload.source.status));
      setUploadMessage(payload.message);
      setWebUrl("");
      setSelectedSourceId(payload.source.id);
      await loadSources();
      await loadSourceDetail(payload.source.id);
      navigateToPage("sources");
    } catch {
      setUploadStage("idle");
      setUploadProgress(0);
      setUploadMessage("Could not add webpage. Check that the backend is running.");
    }
  };

  const sendChat = async () => {
    if (!ensureAuthenticated()) return;
    const question = chatQuestion.trim();
    if (!question || isSendingChat) return;

    setChatError("");
    setIsSendingChat(true);
    setChatMessages((current) => [...current, { role: "user", text: question }]);
    setChatQuestion("");

    try {
      const response = await fetchWithAuth(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          answer_language: language,
          source_id: selectedSourceId || null
        })
      });

      if (!response.ok) throw new Error("Chat failed");

      const payload: {
        answer: string;
        answer_language: string;
        source: string;
        citations: string[];
      } = await response.json();

      setChatMessages((current) => [
        ...current,
        {
          role: "assistant",
          text: payload.answer,
          meta: summarizeCitations(payload.citations)
        }
      ]);
      await loadHistory();
    } catch {
      setChatError("I could not reach the backend just now. Check that the API server is running.");
    } finally {
      setIsSendingChat(false);
    }
  };

  const clearHistory = async () => {
    if (!ensureAuthenticated()) return;
    if (isClearingHistory) return;
    setIsClearingHistory(true);
    try {
      await fetchWithAuth(`${API_BASE_URL}/history`, { method: "DELETE" });
      await loadHistory();
    } finally {
      setIsClearingHistory(false);
    }
  };

  const downloadCleaned = (source: Source) => {
    if (!ensureAuthenticated()) return;
    if (!source.cleanedDownloadUrl) return;
    window.open(`${API_BASE_URL}${source.cleanedDownloadUrl}?token=${encodeURIComponent(authToken)}`, "_blank");
  };

  const submitAuth = async () => {
    setAuthBusy(true);
    setAuthError("");

    try {
      const response = await fetch(`${API_BASE_URL}/auth/${authMode}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: authEmail,
          password: authPassword
        })
      });

      if (!response.ok) {
        const payload = await response.json().catch(() => null);
        throw new Error(payload?.detail ?? "Authentication failed");
      }

      const payload: { access_token: string; user: AuthUser } = await response.json();
      window.localStorage.setItem("linguavault-token", payload.access_token);
      setAuthToken(payload.access_token);
      setCurrentUser(payload.user);
      setAuthOpen(false);
      setAuthError("");
      void Promise.all([loadSources(payload.access_token), loadHistory(payload.access_token)]);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Authentication failed";
      setAuthError(message);
    } finally {
      setAuthBusy(false);
      setAuthReady(true);
    }
  };

  const logout = () => {
    clearAuthState();
    navigateToPage("home");
    setAuthOpen(true);
  };

  return (
    <main className={`site-shell ${isDark ? "dark" : "light"}`}>
      <CursorTrail />

      <header className="site-nav glass-card">
        <button className="brand" onClick={() => navigateToPage("home")} aria-label="Open home">
          <span className="brand-mark">
            <Icon name="spark" label="LinguaVault" />
          </span>
          <span>
            <strong>LinguaVault</strong>
            <small>Ask your documents</small>
          </span>
        </button>

        <nav className="nav-tabs" aria-label="Main pages">
          <button className={page === "home" ? "active" : ""} onClick={() => navigateToPage("home")}>
            Home
          </button>
          <button className={page === "sources" ? "active" : ""} onClick={() => navigateToPage("sources")}>
            Sources
          </button>
          <button className={page === "history" ? "active" : ""} onClick={() => navigateToPage("history")}>
            History
          </button>
        </nav>

        <div className="nav-actions">
          {currentUser ? (
            <div className="user-chip">
              <span>{currentUser.email}</span>
              <button type="button" onClick={logout}>Log out</button>
            </div>
          ) : (
            <button className="secondary-action nav-auth-button" type="button" onClick={() => setAuthOpen(true)}>
              {authReady ? "Sign in" : "Checking..."}
            </button>
          )}

          <button
            className="theme-button"
            onClick={() => setTheme(isDark ? "light" : "dark")}
            aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
            title={isDark ? "Light mode" : "Dark mode"}
          >
            <Icon name={isDark ? "sun" : "moon"} label={isDark ? "Light mode" : "Dark mode"} />
          </button>
        </div>
      </header>

      <section className="page-wrap">
        {page === "home" && (
          <section className="home-grid">
            <div className="hero-copy">
              <span className="soft-label">Simple multilingual assistant</span>
              <h1>Upload a file. Ask a question. Get a clear answer.</h1>
              <p>
                Built for clients and teams who just want answers without digging through documents.
              </p>
            </div>

            <section className="upload-card glass-card" aria-label="Upload document">
              <div className="mode-switch" aria-label="Choose input type">
                <button className={inputMode === "file" ? "active" : ""} onClick={() => setInputMode("file")}>
                  <Icon name="upload" label="Upload" />
                  File
                </button>
                <button className={inputMode === "link" ? "active" : ""} onClick={() => setInputMode("link")}>
                  <Icon name="link" label="Web link" />
                  Web link
                </button>
              </div>

              {inputMode === "file" ? (
                <div
                  className={`drop-card ${isDragging ? "dragging" : ""}`}
                  onDragOver={(event) => {
                    event.preventDefault();
                    setIsDragging(true);
                  }}
                  onDragLeave={() => setIsDragging(false)}
                  onDrop={handleDrop}
                >
                  <div className="drop-icon">
                    <Icon name="upload" label="Upload file" />
                  </div>
                  <h2>Add your document</h2>
                  <p>PDF, DOCX, TXT, or CSV.</p>
                  <input
                    ref={fileInputRef}
                    className="hidden-input"
                    type="file"
                    accept=".pdf,.doc,.docx,.txt,.csv"
                    onChange={(event) => handleFileChange(event.target.files?.[0])}
                  />
                  <div className="upload-actions">
                    <button className="primary-action" type="button" onClick={() => fileInputRef.current?.click()}>
                      Choose file
                    </button>
                    <button
                      className="secondary-action"
                      type="button"
                      disabled={!selectedFile}
                      onClick={startUpload}
                    >
                      Start upload
                    </button>
                  </div>
                </div>
              ) : (
                <div className="link-card">
                  <label htmlFor="web-source">Paste webpage link</label>
                  <div className="input-line">
                    <Icon name="link" label="Webpage" />
                    <input
                      id="web-source"
                      placeholder="https://example.com/policy"
                      value={webUrl}
                      onChange={(event) => setWebUrl(event.target.value)}
                    />
                  </div>
                  <button className="primary-action" type="button" onClick={addWebpage}>
                    Add webpage
                  </button>
                </div>
              )}

              <div className="upload-status" aria-live="polite">
                <div>
                  <span>Selected file</span>
                  <strong>{selectedFileName || "No file selected"}</strong>
                </div>
                <span className={`stage-badge ${uploadStage}`}>{uploadLabel}</span>
                <div className="progress-track" aria-label={`Upload progress ${uploadProgress}%`}>
                  <i style={{ width: `${uploadProgress}%` }} />
                </div>
                <p className="support-text">
                  {currentUser ? uploadMessage : "Sign in to upload files, add webpages, and save your own workspace."}
                </p>
              </div>

              <div className="simple-options">
                <label htmlFor="answer-language">Answer language</label>
                <select id="answer-language" value={language} onChange={(event) => setLanguage(event.target.value)}>
                  <option>Same as user</option>
                  <option>English</option>
                  <option>Hindi</option>
                  <option>Spanish</option>
                  <option>French</option>
                  <option>Tamil</option>
                  <option>Bengali</option>
                </select>
              </div>
            </section>
          </section>
        )}

        {page === "sources" && (
          <section className="content-page glass-card">
            <div className="section-title">
              <div>
                <span className="soft-label">Sources</span>
                <h1>Your uploaded knowledge</h1>
              </div>
              <button className="secondary-action" type="button" onClick={() => void loadSources()}>
                <Icon name="refresh" label="Refresh" />
                Refresh
              </button>
            </div>

            {loadingSources ? (
              <p className="support-text">Loading sources...</p>
            ) : !currentUser ? (
              <p className="support-text">Sign in to view the sources in your workspace.</p>
            ) : (
              <div className="source-grid">
                {sources.map((source) => (
                  <article
                    className={`source-tile ${selectedSourceId === source.id ? "selected" : ""}`}
                    key={source.id}
                  >
                    <button
                      className="source-main"
                      type="button"
                      onClick={() => setSelectedSourceId(source.id)}
                    >
                      <div className="tile-icon">
                        <Icon name="file" label={source.kind} />
                      </div>
                      <div>
                        <h3>{source.name}</h3>
                        <p>
                          {source.kind} · {source.language} · {formatDateLabel(source.updatedAt)}
                        </p>
                      </div>
                      <span className={`status-pill ${sourceStatusClass(source.status)}`}>{source.status}</span>
                    </button>

                    <div className="source-progress">
                      <div className="progress-track compact" aria-label={`${source.progress}% complete`}>
                        <i style={{ width: `${source.progress}%` }} />
                      </div>
                      <p>{source.status === "Ready" ? "Ready for questions." : source.statusDetail ?? "Preparing your file."}</p>
                    </div>

                    <div className="source-actions">
                      <button
                        type="button"
                        disabled={!isSourceReady(source.status)}
                        onClick={() => {
                          setSelectedSourceId(source.id);
                          setChatOpen(true);
                        }}
                      >
                        Ask
                      </button>
                      <button
                        type="button"
                        disabled={!source.cleanedDownloadUrl || !isSourceReady(source.status)}
                        onClick={() => downloadCleaned(source)}
                      >
                        <Icon name="download" label="Download" />
                        Download clean text
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}

        {page === "history" && (
          <section className="content-page glass-card">
            <div className="section-title">
              <div>
                <span className="soft-label">History</span>
                <h1>Previous questions</h1>
              </div>
              <button className="secondary-action" type="button" onClick={clearHistory} disabled={isClearingHistory}>
                {isClearingHistory ? "Clearing..." : "Clear history"}
              </button>
            </div>

            {loadingHistory ? (
              <p className="support-text">Loading history...</p>
            ) : !currentUser ? (
              <p className="support-text">Sign in to view the questions saved in your workspace.</p>
            ) : history.length === 0 ? (
              <p className="support-text">No questions yet. Open the chat widget and ask your first one.</p>
            ) : (
              <div className="history-list">
                {history.map((item) => (
                  <article className="history-card" key={item.id}>
                    <Icon name="history" label="History item" />
                    <div>
                      <h3>{item.question}</h3>
                      <p>{item.source}</p>
                    </div>
                    <span>{formatDateLabel(item.createdAt)}</span>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}
      </section>

      {authOpen && (
        <section className="auth-overlay" aria-label="Authentication">
          <div className="auth-card glass-card">
            <div className="auth-top">
              <div>
                <span className="soft-label">Workspace access</span>
                <h2>{authMode === "login" ? "Sign in to LinguaVault" : "Create your account"}</h2>
              </div>
              <button type="button" onClick={() => setAuthOpen(false)}>Close</button>
            </div>

            <div className="auth-tabs">
              <button
                type="button"
                className={authMode === "login" ? "active" : ""}
                onClick={() => setAuthMode("login")}
              >
                Sign in
              </button>
              <button
                type="button"
                className={authMode === "signup" ? "active" : ""}
                onClick={() => setAuthMode("signup")}
              >
                Sign up
              </button>
            </div>

            <div className="auth-form">
              <label htmlFor="auth-email">Email</label>
              <div className="input-line">
                <input
                  id="auth-email"
                  type="email"
                  value={authEmail}
                  onChange={(event) => setAuthEmail(event.target.value)}
                  placeholder="you@example.com"
                />
              </div>

              <label htmlFor="auth-password">Password</label>
              <div className="input-line">
                <input
                  id="auth-password"
                  type="password"
                  value={authPassword}
                  onChange={(event) => setAuthPassword(event.target.value)}
                  placeholder="Minimum 6 characters"
                />
              </div>

              <button className="primary-action" type="button" onClick={submitAuth} disabled={authBusy}>
                {authBusy ? "Please wait..." : authMode === "login" ? "Sign in" : "Create account"}
              </button>

              {authError ? <p className="auth-error">{authError}</p> : null}
            </div>
          </div>
        </section>
      )}

      <section className={`chat-widget ${chatOpen ? "open" : ""}`} aria-label="Chatbot assistant">
        {chatOpen && (
          <div className="chat-box glass-card">
            <div className="chat-head">
              <div>
                <strong>Document Assistant</strong>
                <span>
                  {selectedSourceDetail?.name ? `Answering from ${selectedSourceDetail.name}` : "Answering from your workspace"}
                </span>
              </div>
              <button type="button" onClick={() => setChatOpen(false)} aria-label="Close chat">
                Close
              </button>
            </div>

            <div className="chat-body">
              {!currentUser ? <p className="support-text">Sign in to ask questions from your own sources.</p> : null}
              {chatMessages.map((message, index) => (
                <article key={`${message.role}-${index}`} className={message.role === "user" ? "user-message" : "bot-message"}>
                  <ChatRichText text={message.text} />
                  {message.meta ? <small>{message.meta}</small> : null}
                </article>
              ))}
              {chatError ? <p className="chat-error">{chatError}</p> : null}
            </div>

            <form
              className="chat-input"
              onSubmit={(event) => {
                event.preventDefault();
                void sendChat();
              }}
            >
              <input
                aria-label="Ask chatbot"
                placeholder="Ask a question..."
                value={chatQuestion}
                onChange={(event) => setChatQuestion(event.target.value)}
              />
              <button aria-label="Send message" disabled={isSendingChat}>
                <Icon name="send" label="Send" />
              </button>
            </form>
          </div>
        )}

        <button className="chat-launcher" type="button" onClick={() => setChatOpen((current) => !current)} aria-label="Open chat">
          <Icon name={chatOpen ? "check" : "chat"} label="Chat" />
        </button>
      </section>
    </main>
  );
}

export default function HomePage() {
  return <LinguaVaultApp initialPage="home" />;
}
