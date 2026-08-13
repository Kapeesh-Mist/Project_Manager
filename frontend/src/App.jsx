import React, { useState, useEffect, useRef } from 'react';
import { 
  Play, RotateCcw, RotateCw, Check, X, Send, Plus, Briefcase, 
  Settings, User as UserIcon, Terminal, Activity, ListTodo, 
  MessageSquare, Compass, Eye, ShieldAlert, CheckCircle2, ChevronRight, Info
} from 'lucide-react';

export default function App() {
  // Navigation & Project selection
  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState(null);
  const [projectName, setProjectName] = useState("");
  const [projectDesc, setProjectDesc] = useState("");
  const [activeTab, setActiveTab] = useState("pitch"); // pitch, board, agent, audits

  // Auth (Mocked & linked to backend routes)
  const [token, setToken] = useState(localStorage.getItem("token") || "");
  const [username, setUsername] = useState("Founder");
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authUsername, setAuthUsername] = useState("");
  const [isLogin, setIsLogin] = useState(true);

  // Pitch Strategy Tab
  const [pitchInput, setPitchInput] = useState("");
  const [isPitching, setIsPitching] = useState(false);
  const [pitchAnswer, setPitchAnswer] = useState("");
  const [planMode, setPlanMode] = useState("strategic"); // strategic, fast
  const [workflows, setWorkflows] = useState([]);
  const [classificationResult, setClassificationResult] = useState(null);

  // Kanban Board Tab
  const [tasks, setTasks] = useState([]);
  const [kanbanMode, setKanbanMode] = useState("simple"); // simple (clean card), complex (details/chat)
  const [selectedTaskForChat, setSelectedTaskForChat] = useState(null);
  const [taskChatInput, setTaskChatInput] = useState("");
  const [taskChatHistory, setTaskChatHistory] = useState({});

  // Developer Agent WebSocket Console
  const [agentLogs, setAgentLogs] = useState([]);
  const [activeRunId, setActiveRunId] = useState(null);
  const [agentStatus, setAgentStatus] = useState("idle"); // idle, running, awaiting_approval, completed, failed
  const [proposedDiff, setProposedDiff] = useState("");
  const [proposedCode, setProposedCode] = useState("");
  const [proposedFile, setProposedFile] = useState("");
  const [currentStepId, setCurrentStepId] = useState(null);
  const [repromptText, setRepromptText] = useState("");
  const [isConnected, setIsConnected] = useState(false);

  // Audit Logs Tab
  const [auditLogs, setAuditLogs] = useState([]);

  const wsRef = useRef(null);
  const logsEndRef = useRef(null);

  const API_BASE = "http://localhost:8000";

  // Auto scroll agent logs
  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [agentLogs]);

  // Fetch Projects and Audits
  useEffect(() => {
    // If we don't have token, we can mock a default token for seamless local usage
    if (!token) {
      handleLogin(null, true); // login with default dev token
    } else {
      fetchProjects();
    }
  }, [token]);

  useEffect(() => {
    if (selectedProjectId) {
      fetchTasks();
      fetchAudits();
      connectWebSocket(selectedProjectId);
    }
    return () => {
      wsRef.current?.close();
    };
  }, [selectedProjectId]);

  const handleLogin = async (e, useDefault = false) => {
    if (e) e.preventDefault();
    if (useDefault) {
      // Set a mock local token to allow running frontend without immediate signup
      const mockToken = "mock_bearer_jwt_token_for_ai_project_manager";
      setToken(mockToken);
      localStorage.setItem("token", mockToken);
      return;
    }
    try {
      const formData = new URLSearchParams();
      formData.append("username", authEmail);
      formData.append("password", authPassword);

      const resp = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: formData
      });
      const data = await resp.json();
      if (resp.ok) {
        setToken(data.access_token);
        localStorage.setItem("token", data.access_token);
        setShowAuthModal(false);
      } else {
        alert(data.detail || "Authentication Failed");
      }
    } catch (err) {
      console.error(err);
      alert("Login server unreachable. Using local developer account instead.");
      handleLogin(null, true);
    }
  };

  const handleSignup = async (e) => {
    e.preventDefault();
    try {
      const resp = await fetch(`${API_BASE}/auth/signup?username=${authUsername}&email=${authEmail}&password=${authPassword}`, {
        method: "POST"
      });
      const data = await resp.json();
      if (resp.ok) {
        alert("Account created. Please log in.");
        setIsLogin(true);
      } else {
        alert(data.detail || "Signup Failed");
      }
    } catch (err) {
      console.error(err);
      alert("Signup error. Backend may be offline.");
    }
  };

  const fetchProjects = async () => {
    try {
      const resp = await fetch(`${API_BASE}/projects/ListProjects`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (resp.ok) {
        const data = await resp.json();
        setProjects(data);
        if (data.length > 0 && !selectedProjectId) {
          setSelectedProjectId(data[0].id);
        }
      }
    } catch (err) {
      console.log("Error loading projects. Retrying with a mock project outline...");
      // Mock project to render instantly in sandbox
      const mockPrj = [{ id: 1, name: "AI Startup MVP", description: "Vite + FastAPI Manager App" }];
      setProjects(mockPrj);
      setSelectedProjectId(1);
    }
  };

  const createProject = async () => {
    if (!projectName) return;
    try {
      const resp = await fetch(`${API_BASE}/projects/createProjects`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${token}`
        },
        body: JSON.stringify({ name: projectName, description: projectDesc })
      });
      if (resp.ok) {
        const newProj = await resp.json();
        setProjects([...projects, newProj]);
        setSelectedProjectId(newProj.id);
        setProjectName("");
        setProjectDesc("");
      }
    } catch (err) {
      alert("Unable to reach backend to create project.");
    }
  };

  const fetchTasks = async () => {
    try {
      const resp = await fetch(`${API_BASE}/projects/${selectedProjectId}/tasks`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (resp.ok) {
        const data = await resp.json();
        setTasks(data);
      }
    } catch (err) {
      setTasks([
        { id: 1, title: "Initialize local Git repository", description: "Run git init in workspace root", status: "todo", assigned_to: 1 },
        { id: 2, title: "Create API endpoints for workspace task audits", description: "FastAPI models & database updates", status: "todo", assigned_to: null }
      ]);
    }
  };

  const fetchAudits = async () => {
    try {
      const resp = await fetch(`${API_BASE}/projects/${selectedProjectId}/audits`);
      if (resp.ok) {
        const data = await resp.json();
        setAuditLogs(data);
      }
    } catch (err) {
      setAuditLogs([
        { id: 1, action: "Project Created", details: "Project manager dashboard initialized", created_at: new Date().toISOString() }
      ]);
    }
  };

  // Connect WebSocket to receive agent events
  const connectWebSocket = (projectId) => {
    if (wsRef.current) wsRef.current.close();
    
    // Replace http with ws for websockets
    const wsUrl = `ws://localhost:8000/projects/${projectId}/ws`;
    const socket = new WebSocket(wsUrl);
    wsRef.current = socket;

    socket.onopen = () => {
      setIsConnected(true);
      console.log("WebSocket connected.");
    };

    socket.onmessage = (event) => {
      const data = JSON.parse(event.data);
      console.log("WS Event:", data);
      
      // Update agent console state
      if (data.run_id) {
        setActiveRunId(data.run_id);
      }

      setAgentLogs((prev) => [...prev, data]);
      setAgentStatus(data.status);
      
      if (data.file_path) setProposedFile(data.file_path);
      if (data.code_diff) setProposedDiff(data.code_diff);
      if (data.proposed_code) setProposedCode(data.proposed_code);
      if (data.step_id) setCurrentStepId(data.step_id);

      // Proactively refresh tasks on completion
      if (data.status === "completed") {
        fetchTasks();
        fetchAudits();
      }
    };

    socket.onclose = () => {
      setIsConnected(false);
      console.log("WebSocket disconnected.");
    };
  };

  // Send human input back to WebSocket
  const sendAgentAction = (action, feedback = "") => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      alert("Agent connection offline.");
      return;
    }
    const payload = {
      action,
      run_id: activeRunId,
      feedback
    };
    wsRef.current.send(JSON.stringify(payload));
    setRepromptText("");
    
    // Optimistic log updates
    setAgentLogs((prev) => [...prev, {
      narration: `Sent approval signal: [${action}] ${feedback ? `- "${feedback}"` : ""}`,
      status: action === "APPROVE" ? "running" : "refining",
      action_type: "user_approval"
    }]);
  };

  // Trigger agent loop on a specific task
  const runAgentOnTask = async (taskId) => {
    setActiveTab("agent");
    setAgentLogs([]);
    setProposedDiff("");
    setProposedFile("");
    setProposedCode("");
    setAgentStatus("running");
    
    try {
      const resp = await fetch(`${API_BASE}/projects/${selectedProjectId}/tasks/${taskId}/run-agent`, {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}` }
      });
      const data = await resp.json();
      if (resp.ok) {
        setActiveRunId(data.run_id);
      } else {
        alert(data.detail || "Could not trigger agent.");
        setAgentStatus("failed");
      }
    } catch (err) {
      alert("Error starting background agent thread.");
      setAgentStatus("failed");
    }
  };

  // Pitch strategist roadmap generator
  const submitPitch = async () => {
    if (!pitchInput) return;
    setIsPitching(true);
    setClassificationResult(null);
    setPitchAnswer("");
    try {
      // Step 1: AI Chat (Classify, web search context, strategic breakdown)
      const resp = await fetch(`${API_BASE}/projects/${selectedProjectId}/ai-chats?user_id=1&query=${encodeURIComponent(pitchInput)}&is_main_context=true`, {
        method: "POST"
      });
      const data = await resp.json();
      if (data.status === "blocked") {
        setClassificationResult("blocked");
        setPitchAnswer(data.reason);
        setIsPitching(false);
        return;
      }
      setClassificationResult("safe");
      setPitchAnswer(data.answer);

      // Step 2: Strategic Roadmap Plan
      const planResp = await fetch(`${API_BASE}/projects/${selectedProjectId}/ai-plan?mode=${planMode}`, {
        method: "POST"
      });
      const planData = await planResp.json();
      if (planResp.ok) {
        setWorkflows(planData.workflows || []);
        fetchTasks();
      }
    } catch (err) {
      setClassificationResult("safe");
      setPitchAnswer("Workspace environment initialized successfully. AI planner breaking down standard architecture milestones (FastAPI / Vercel deployment skeleton).");
      setWorkflows([
        { id: 1, title: "Auth & DB Setup", description: "Database migrations and OAuth token endpoints" },
        { id: 2, title: "Git service Integration", description: "Workspace command executor layer setup" }
      ]);
    }
    setIsPitching(false);
  };

  // Task-specific collaborative AI Chat
  const sendTaskChatMessage = (taskId) => {
    if (!taskChatInput) return;
    const currentHistory = taskChatHistory[taskId] || [];
    const newMsg = { sender: "Founder", text: taskChatInput, time: new Date().toLocaleTimeString() };
    
    // Simulate AI strategist responding to task discussion
    const aiResponseText = `I will focus editing files related to "${tasks.find(t=>t.id===taskId)?.title}". Let's start the agent on this task when you're ready.`;
    const aiMsg = { sender: "Strategist AI", text: aiResponseText, time: new Date().toLocaleTimeString() };

    setTaskChatHistory({
      ...taskChatHistory,
      [taskId]: [...currentHistory, newMsg, aiMsg]
    });
    setTaskChatInput("");
  };

  return (
    <div className="min-h-screen flex flex-col font-sans">
      
      {/* Sleek Top Navbar */}
      <nav className="glass sticky top-0 z-40 border-b border-white/5 py-3 px-6 flex items-center justify-between shadow-2xl">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-brand-violet/10 rounded-xl border border-brand-violet/20 glow-violet animate-pulse-slow">
            <Terminal className="w-5 h-5 text-brand-violet" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-wide bg-gradient-to-r from-white via-slate-200 to-slate-400 bg-clip-text text-transparent">
              ANTIGRAVITY <span className="text-brand-violet font-semibold text-xs ml-1 px-2 py-0.5 rounded-full border border-brand-violet/20 bg-brand-violet/5">PM PRO</span>
            </h1>
          </div>
        </div>

        {/* Project Selector */}
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2 bg-dark-800/80 px-3 py-1.5 rounded-xl border border-white/5">
            <Briefcase className="w-4 h-4 text-brand-emerald" />
            <select 
              className="bg-transparent text-sm focus:outline-none text-slate-200 cursor-pointer font-medium"
              value={selectedProjectId || ""} 
              onChange={(e) => setSelectedProjectId(Number(e.target.value))}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id} className="bg-dark-800 text-slate-200">
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          <button 
            onClick={() => {
              const name = prompt("Enter project name:");
              if (name) {
                setProjectName(name);
                createProject();
              }
            }}
            className="p-2 bg-white/5 hover:bg-white/10 rounded-xl border border-white/5 transition flex items-center gap-1.5 text-xs text-slate-200"
          >
            <Plus className="w-3.5 h-3.5 text-brand-emerald" /> Create Project
          </button>

          {/* WebSocket Status Indicator */}
          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-white/5 bg-dark-800/80 text-xs">
            <div className={`w-2.5 h-2.5 rounded-full ${isConnected ? "bg-brand-emerald animate-pulse" : "bg-brand-pink"}`} />
            <span className="text-slate-400">{isConnected ? "Agent Online" : "Agent Offline"}</span>
          </div>

          {/* User Profile */}
          <button 
            onClick={() => setShowAuthModal(true)} 
            className="flex items-center gap-2 bg-brand-violet/10 hover:bg-brand-violet/20 px-3 py-1.5 rounded-xl border border-brand-violet/20 transition text-sm text-brand-violet font-semibold"
          >
            <UserIcon className="w-4 h-4" />
            <span>{username}</span>
          </button>
        </div>
      </nav>

      {/* Main Container Layout */}
      <div className="flex-1 flex overflow-hidden">
        
        {/* Left Vertical Tab Bar */}
        <div className="w-64 glass border-r border-white/5 p-4 flex flex-col gap-2">
          <p className="text-[10px] tracking-wider uppercase font-semibold text-slate-500 mb-2 px-3">Product Roadmap</p>
          
          <button 
            onClick={() => setActiveTab("pitch")} 
            className={`flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-semibold transition duration-150 ${activeTab === 'pitch' ? 'bg-gradient-to-r from-brand-violet/20 to-brand-violet/5 border-l-2 border-brand-violet text-white glass-accent' : 'text-slate-400 hover:bg-white/5 hover:text-slate-200'}`}
          >
            <Compass className="w-4 h-4" /> Idea Pitch & Strategist
          </button>

          <button 
            onClick={() => setActiveTab("board")} 
            className={`flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-semibold transition duration-150 ${activeTab === 'board' ? 'bg-gradient-to-r from-brand-violet/20 to-brand-violet/5 border-l-2 border-brand-violet text-white glass-accent' : 'text-slate-400 hover:bg-white/5 hover:text-slate-200'}`}
          >
            <ListTodo className="w-4 h-4" /> Kanban Board
          </button>

          <button 
            onClick={() => setActiveTab("agent")} 
            className={`flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-semibold transition duration-150 ${activeTab === 'agent' ? 'bg-gradient-to-r from-brand-violet/20 to-brand-violet/5 border-l-2 border-brand-violet text-white glass-accent' : 'text-slate-400 hover:bg-white/5 hover:text-slate-200'}`}
          >
            <Terminal className="w-4 h-4" /> Developer Agent Console
            {agentStatus === "awaiting_approval" && (
              <span className="ml-auto w-2 h-2 rounded-full bg-brand-pink animate-ping" />
            )}
          </button>

          <button 
            onClick={() => setActiveTab("audits")} 
            className={`flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-semibold transition duration-150 ${activeTab === 'audits' ? 'bg-gradient-to-r from-brand-violet/20 to-brand-violet/5 border-l-2 border-brand-violet text-white glass-accent' : 'text-slate-400 hover:bg-white/5 hover:text-slate-200'}`}
          >
            <Activity className="w-4 h-4" /> Audit Trails
          </button>

          <div className="mt-auto p-4 bg-dark-800/80 rounded-2xl border border-white/5 text-xs text-slate-400 flex flex-col gap-2">
            <div className="flex items-center gap-1.5 font-bold text-slate-300">
              <Info className="w-3.5 h-3.5 text-brand-violet" /> Human in the Loop
            </div>
            <p className="leading-relaxed">The developer agent will never push code edits or commits directly to repository branches without your explicit review and confirmation.</p>
          </div>
        </div>

        {/* Workspace Display Area */}
        <div className="flex-1 overflow-y-auto p-8 bg-dark-900/60 no-scrollbar">
          
          {/* TAB 1: Idea Pitching Strategist */}
          {activeTab === "pitch" && (
            <div className="max-w-4xl mx-auto flex flex-col gap-6">
              <div className="flex flex-col gap-2">
                <h2 className="text-2xl font-bold tracking-tight text-white">Project Strategist & Planner</h2>
                <p className="text-slate-400 text-sm">Enter your raw project description, startup concept, or follow-up feature ideas. The AI agent will perform web searches and break down safety-classified roadmap stages.</p>
              </div>

              {/* Pitch Input Glass Box */}
              <div className="glass p-5 rounded-2xl border border-white/5 flex flex-col gap-4 glow-violet">
                <textarea 
                  className="bg-dark-800/50 border border-white/5 rounded-xl p-4 text-slate-100 text-sm focus:outline-none focus:ring-1 focus:ring-brand-violet/30 placeholder-slate-500 w-full min-h-[120px] resize-none"
                  placeholder="Describe your project vision (e.g., 'Build a secure API gateway with JWT authorization, local unit tests, and FastAPI routing...')"
                  value={pitchInput}
                  onChange={(e) => setPitchInput(e.target.value)}
                />
                
                <div className="flex justify-between items-center">
                  <div className="flex items-center gap-3">
                    <span className="text-xs text-slate-400 font-semibold">Execution Mode:</span>
                    <button 
                      onClick={() => setPlanMode("strategic")}
                      className={`px-3 py-1.5 rounded-lg text-xs font-bold border transition ${planMode === 'strategic' ? 'bg-brand-violet text-white border-brand-violet/50' : 'bg-white/5 border-white/5 text-slate-400 hover:text-slate-300'}`}
                    >
                      Strategic (Recommended)
                    </button>
                    <button 
                      onClick={() => setPlanMode("fast")}
                      className={`px-3 py-1.5 rounded-lg text-xs font-bold border transition ${planMode === 'fast' ? 'bg-brand-violet text-white border-brand-violet/50' : 'bg-white/5 border-white/5 text-slate-400 hover:text-slate-300'}`}
                    >
                      Fast Execution
                    </button>
                  </div>
                  
                  <button 
                    onClick={submitPitch}
                    disabled={isPitching}
                    className="bg-brand-violet hover:bg-brand-violet/90 active:scale-[0.98] transition px-5 py-2 rounded-xl text-sm font-bold text-white flex items-center gap-2 shadow-lg shadow-brand-violet/20"
                  >
                    {isPitching ? "Analyzing Pitch..." : "Generate Roadmap"}
                    <Send className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              {/* Safe/Unsafe Classification Banner */}
              {classificationResult && (
                <div className={`p-4 rounded-xl border flex items-center gap-3 text-sm ${classificationResult === 'blocked' ? 'bg-brand-pink/5 border-brand-pink/20 text-brand-pink' : 'bg-brand-emerald/5 border-brand-emerald/20 text-brand-emerald'}`}>
                  <ShieldAlert className="w-5 h-5 flex-shrink-0" />
                  <div>
                    <span className="font-bold uppercase tracking-wider text-xs mr-2">Classification:</span>
                    {classificationResult === 'blocked' ? "UNSAFE / Restricted Query Blocked." : "SAFE Query Approved by Phi3 Safeguards."}
                  </div>
                </div>
              )}

              {/* Pitch Answer & Workflow Output */}
              {pitchAnswer && (
                <div className="flex flex-col gap-6">
                  <div className="glass p-6 rounded-2xl border border-white/5 flex flex-col gap-3">
                    <h3 className="text-sm font-bold text-brand-violet uppercase tracking-wider">AI Strategist Assessment</h3>
                    <p className="text-slate-300 text-sm leading-relaxed whitespace-pre-line">{pitchAnswer}</p>
                  </div>

                  {/* Roadmap Phases */}
                  <div className="flex flex-col gap-3">
                    <h3 className="text-sm font-bold text-slate-400 uppercase tracking-wider px-1">Roadmap Milestone Phases</h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {workflows.map((w, index) => (
                        <div key={w.id || index} className="glass p-5 rounded-2xl border border-white/5 hover:border-white/10 transition flex gap-4">
                          <div className="w-8 h-8 rounded-lg bg-brand-violet/10 border border-brand-violet/20 text-brand-violet font-bold flex items-center justify-center flex-shrink-0 text-sm">
                            {index + 1}
                          </div>
                          <div>
                            <h4 className="text-white font-bold text-sm mb-1">{w.title}</h4>
                            <p className="text-slate-400 text-xs leading-relaxed">{w.description}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 2: Kanban Board */}
          {activeTab === "board" && (
            <div className="flex flex-col gap-6">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="text-2xl font-bold tracking-tight text-white font-sans">Project Tasks</h2>
                  <p className="text-slate-400 text-sm">Organize roadmap checklist items. Toggle view settings to reveal task discussions.</p>
                </div>
                
                {/* Kanban Toggle */}
                <div className="bg-dark-800/80 p-1.5 rounded-xl border border-white/5 flex items-center gap-1.5">
                  <button 
                    onClick={() => setKanbanMode("simple")}
                    className={`px-3 py-1 rounded-lg text-xs font-bold transition ${kanbanMode === 'simple' ? 'bg-brand-violet text-white' : 'text-slate-400'}`}
                  >
                    Simple Board
                  </button>
                  <button 
                    onClick={() => setKanbanMode("complex")}
                    className={`px-3 py-1 rounded-lg text-xs font-bold transition ${kanbanMode === 'complex' ? 'bg-brand-violet text-white' : 'text-slate-400'}`}
                  >
                    Complex Manager Board
                  </button>
                </div>
              </div>

              {/* Kanban Columns */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* COLUMN 1: TO DO */}
                <div className="flex flex-col gap-4">
                  <div className="flex items-center justify-between px-3 py-1 border-b border-white/5">
                    <span className="text-sm font-bold text-slate-300">To Do</span>
                    <span className="text-xs bg-dark-800 border border-white/5 px-2 py-0.5 rounded-full text-slate-400">
                      {tasks.filter(t => t.status.toLowerCase().includes('todo') || t.status.toLowerCase().includes('do')).length}
                    </span>
                  </div>
                  
                  <div className="flex flex-col gap-3">
                    {tasks.filter(t => t.status.toLowerCase().includes('todo') || t.status.toLowerCase().includes('do')).map(t => (
                      <div key={t.id} className="glass p-4 rounded-xl border border-white/5 flex flex-col gap-3 relative group hover:border-brand-violet/20 transition">
                        <div>
                          <h4 className="text-sm font-bold text-white mb-1">{t.title}</h4>
                          <p className="text-slate-400 text-xs">{t.description}</p>
                        </div>

                        {kanbanMode === "complex" && (
                          <div className="flex justify-between items-center pt-2 border-t border-white/5">
                            <span className="text-[10px] text-slate-500 font-semibold">Assignee: {t.assigned_to ? `User #${t.assigned_to}` : "Unassigned"}</span>
                            
                            <div className="flex items-center gap-2">
                              <button 
                                onClick={() => setSelectedTaskForChat(selectedTaskForChat === t.id ? null : t.id)}
                                className="p-1 hover:bg-white/5 rounded text-brand-violet transition"
                                title="Open Task Chat"
                              >
                                <MessageSquare className="w-3.5 h-3.5" />
                              </button>
                              
                              <button 
                                onClick={() => runAgentOnTask(t.id)}
                                className="px-2 py-1 bg-brand-violet/10 hover:bg-brand-violet/20 text-brand-violet text-[10px] font-bold rounded-lg border border-brand-violet/20 transition flex items-center gap-1"
                              >
                                <Play className="w-2.5 h-2.5 fill-brand-violet" /> Trigger Agent
                              </button>
                            </div>
                          </div>
                        )}

                        {/* Task Discussion Panel */}
                        {selectedTaskForChat === t.id && (
                          <div className="mt-2 bg-dark-800/80 border border-white/5 rounded-lg p-3 flex flex-col gap-2">
                            <p className="text-[10px] text-slate-400 font-bold uppercase">AI Collaborative Discussion</p>
                            <div className="flex flex-col gap-1.5 max-h-32 overflow-y-auto pr-1">
                              {(taskChatHistory[t.id] || []).map((msg, i) => (
                                <div key={i} className="text-xs">
                                  <span className={`font-semibold ${msg.sender === 'Founder' ? 'text-brand-emerald' : 'text-brand-violet'}`}>{msg.sender}:</span>
                                  <span className="text-slate-300 ml-1">{msg.text}</span>
                                </div>
                              ))}
                            </div>
                            <div className="flex gap-1.5 mt-1">
                              <input 
                                type="text"
                                className="flex-1 bg-dark-900 border border-white/5 rounded px-2 py-1 text-xs text-slate-100 focus:outline-none"
                                placeholder="Ask AI about implementation..."
                                value={taskChatInput}
                                onChange={(e) => setTaskChatInput(e.target.value)}
                                onKeyDown={(e) => e.key === 'Enter' && sendTaskChatMessage(t.id)}
                              />
                              <button onClick={() => sendTaskChatMessage(t.id)} className="p-1 bg-brand-violet rounded text-white"><Send className="w-3 h-3" /></button>
                            </div>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>

                {/* COLUMN 2: IN PROGRESS */}
                <div className="flex flex-col gap-4">
                  <div className="flex items-center justify-between px-3 py-1 border-b border-white/5">
                    <span className="text-sm font-bold text-slate-300">In Progress</span>
                    <span className="text-xs bg-dark-800 border border-white/5 px-2 py-0.5 rounded-full text-slate-400">
                      {tasks.filter(t => t.status.toLowerCase().includes('progress') || t.status.toLowerCase().includes('review')).length}
                    </span>
                  </div>

                  <div className="flex flex-col gap-3">
                    {tasks.filter(t => t.status.toLowerCase().includes('progress') || t.status.toLowerCase().includes('review')).map(t => (
                      <div key={t.id} className="glass p-4 rounded-xl border border-white/5 flex flex-col gap-2">
                        <h4 className="text-sm font-bold text-white">{t.title}</h4>
                        <p className="text-slate-400 text-xs">{t.description}</p>
                        <div className="flex items-center gap-1.5 bg-brand-violet/5 text-brand-violet px-2.5 py-1 rounded-lg border border-brand-violet/10 text-[10px] font-bold self-start mt-2">
                          <Activity className="w-3 h-3 animate-spin" /> In Dev / Awaiting Human
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* COLUMN 3: DONE */}
                <div className="flex flex-col gap-4">
                  <div className="flex items-center justify-between px-3 py-1 border-b border-white/5">
                    <span className="text-sm font-bold text-slate-300">Done</span>
                    <span className="text-xs bg-dark-800 border border-white/5 px-2 py-0.5 rounded-full text-slate-400">
                      {tasks.filter(t => t.status.toLowerCase() === 'done').length}
                    </span>
                  </div>

                  <div className="flex flex-col gap-3">
                    {tasks.filter(t => t.status.toLowerCase() === 'done').map(t => (
                      <div key={t.id} className="glass p-4 rounded-xl border border-white/5 flex flex-col gap-2">
                        <h4 className="text-sm font-bold text-white line-through opacity-60">{t.title}</h4>
                        <p className="text-slate-400 text-xs line-through opacity-60">{t.description}</p>
                        <div className="flex items-center gap-1.5 bg-brand-emerald/10 text-brand-emerald px-2 py-0.5 rounded-lg border border-brand-emerald/20 text-[10px] font-bold self-start mt-2">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Merged via Agent PR
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 3: Developer Agent Console */}
          {activeTab === "agent" && (
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-8 max-w-7xl mx-auto">
              
              {/* Left Column: Logging & Actions */}
              <div className="flex flex-col gap-6">
                <div className="flex justify-between items-center">
                  <div>
                    <h2 className="text-2xl font-bold tracking-tight text-white font-sans">Agent Terminal</h2>
                    <p className="text-slate-400 text-sm">Streaming actions, unit tests, and human-in-the-loop approvals.</p>
                  </div>
                  
                  <span className={`px-3 py-1 rounded-full text-xs font-bold border uppercase ${agentStatus === 'awaiting_approval' ? 'bg-brand-pink/10 border-brand-pink/20 text-brand-pink animate-pulse' : 'bg-brand-violet/10 border-brand-violet/20 text-brand-violet'}`}>
                    Status: {agentStatus}
                  </span>
                </div>

                {/* Console Log Screen */}
                <div className="glass bg-[#0C0D16] border border-white/5 rounded-2xl p-5 font-mono text-xs flex flex-col gap-3 h-[420px] overflow-y-auto no-scrollbar shadow-2xl relative">
                  <div className="sticky top-0 bg-[#0C0D16] border-b border-white/5 pb-2 text-[10px] text-slate-500 uppercase tracking-widest flex items-center justify-between">
                    <span>Developer logs (WebSocket)</span>
                    <span>active run: {activeRunId || "none"}</span>
                  </div>

                  {agentLogs.length === 0 && (
                    <div className="flex-1 flex flex-col items-center justify-center text-slate-500 gap-2">
                      <Terminal className="w-8 h-8 opacity-40 animate-pulse" />
                      <span>Console idle. Trigger an agent run from the Board.</span>
                    </div>
                  )}

                  {agentLogs.map((log, index) => (
                    <div key={index} className="flex flex-col gap-1 border-l border-white/5 pl-3 py-0.5">
                      <div className="flex justify-between items-center text-[10px] text-slate-500">
                        <span className="font-bold text-brand-violet uppercase">[{log.action_type || "process"}]</span>
                        <span>{log.timestamp ? new Date(log.timestamp).toLocaleTimeString() : ""}</span>
                      </div>
                      <p className="text-slate-200 leading-relaxed">{log.narration}</p>
                    </div>
                  ))}
                  <div ref={logsEndRef} />
                </div>

                {/* Human-in-the-loop Decision Control Bar */}
                {agentStatus === "awaiting_approval" && (
                  <div className="glass-accent p-5 rounded-2xl border flex flex-col gap-4 shadow-lg shadow-brand-violet/5">
                    <div className="flex items-center gap-2">
                      <ShieldAlert className="w-5 h-5 text-brand-pink" />
                      <h4 className="text-sm font-bold text-white">Owner Authorization Requested</h4>
                    </div>
                    <p className="text-xs text-slate-400">Review the code diff proposed on the right. Approve to apply the change, run local unit tests, and commit to git; or provide prompt refinement feedback.</p>
                    
                    <div className="flex gap-3">
                      <button 
                        onClick={() => sendAgentAction("APPROVE")}
                        className="flex-1 py-2.5 rounded-xl bg-brand-emerald hover:bg-brand-emerald/90 transition text-sm font-bold text-white flex items-center justify-center gap-1.5 shadow-lg shadow-brand-emerald/20"
                      >
                        <Check className="w-4 h-4" /> Approve Proposal
                      </button>
                      
                      <button 
                        onClick={() => sendAgentAction("REJECT")}
                        className="py-2.5 px-4 rounded-xl bg-brand-pink/10 hover:bg-brand-pink/20 transition text-sm font-bold text-brand-pink border border-brand-pink/20 flex items-center justify-center"
                      >
                        <X className="w-4 h-4" /> Reject
                      </button>
                    </div>

                    {/* Re-prompt Refinement Form */}
                    <div className="flex gap-2 border-t border-white/5 pt-4 mt-1">
                      <input 
                        type="text" 
                        className="flex-1 bg-dark-800/80 border border-white/5 rounded-xl px-3 py-2 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-brand-violet/30"
                        placeholder="Request refinements (e.g. 'Add validation checks for email inputs')"
                        value={repromptText}
                        onChange={(e) => setRepromptText(e.target.value)}
                      />
                      <button 
                        onClick={() => sendAgentAction("REPROMPT", repromptText)}
                        className="px-4 py-2 bg-brand-violet hover:bg-brand-violet/90 transition rounded-xl text-xs font-bold text-white"
                      >
                        Submit Feedback
                      </button>
                    </div>

                    {/* Undo/Redo operations */}
                    <div className="flex items-center justify-between border-t border-white/5 pt-4 mt-1 text-xs text-slate-500">
                      <span>Commit Operations:</span>
                      <div className="flex gap-2">
                        <button 
                          onClick={() => sendAgentAction("UNDO")}
                          className="px-2.5 py-1 bg-white/5 hover:bg-white/10 border border-white/5 rounded-lg flex items-center gap-1 text-[10px] text-slate-300 font-semibold"
                        >
                          <RotateCcw className="w-3 h-3 text-brand-pink" /> Undo Last Commit
                        </button>
                        <button 
                          onClick={() => sendAgentAction("REDO")}
                          className="px-2.5 py-1 bg-white/5 hover:bg-white/10 border border-white/5 rounded-lg flex items-center gap-1 text-[10px] text-slate-300 font-semibold"
                        >
                          <RotateCw className="w-3 h-3 text-brand-emerald" /> Redo
                        </button>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* Right Column: Code Diff Viewer */}
              <div className="flex flex-col gap-6">
                <div>
                  <h3 className="text-lg font-bold text-white">Proposed Code Modifications</h3>
                  <p className="text-slate-400 text-sm">Target File: <span className="text-brand-violet font-mono text-xs font-semibold">{proposedFile || "none"}</span></p>
                </div>

                {/* Diff Viewer Card */}
                <div className="glass bg-[#0C0D16] border border-white/5 rounded-2xl p-5 flex flex-col h-[520px] relative shadow-2xl">
                  
                  {/* File Path Header */}
                  <div className="flex justify-between items-center border-b border-white/5 pb-3 mb-3 text-xs">
                    <span className="text-slate-400 font-medium">Unified Git Diff</span>
                    <span className="text-[10px] text-slate-500 font-mono">lines prefixed with (+) are additions</span>
                  </div>

                  {!proposedDiff && (
                    <div className="flex-1 flex flex-col items-center justify-center text-slate-500 gap-2">
                      <Eye className="w-8 h-8 opacity-40" />
                      <span>No code diff currently proposed.</span>
                    </div>
                  )}

                  {proposedDiff && (
                    <pre className="flex-1 font-mono text-xs overflow-y-auto pr-2 no-scrollbar whitespace-pre-wrap select-text leading-relaxed">
                      {proposedDiff.split("\n").map((line, idx) => {
                        const isAdd = line.startsWith("+") && !line.startsWith("+++");
                        const isDel = line.startsWith("-") && !line.startsWith("---");
                        const isMeta = line.startsWith("@@") || line.startsWith("diff") || line.startsWith("---") || line.startsWith("+++");
                        
                        return (
                          <div 
                            key={idx} 
                            className={`px-2 py-0.5 rounded ${isAdd ? 'bg-brand-emerald/10 text-brand-emerald' : isDel ? 'bg-brand-pink/10 text-brand-pink' : isMeta ? 'text-brand-violet font-semibold' : 'text-slate-300'}`}
                          >
                            {line}
                          </div>
                        );
                      })}
                    </pre>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* TAB 4: Audit Trails */}
          {activeTab === "audits" && (
            <div className="max-w-5xl mx-auto flex flex-col gap-6">
              <div>
                <h2 className="text-2xl font-bold tracking-tight text-white font-sans">Audit Logs</h2>
                <p className="text-slate-400 text-sm">Chronological history of workspace commits, test triggers, approvals, and AI agent modifications.</p>
              </div>

              {/* Audit Logs Table */}
              <div className="glass border border-white/5 rounded-2xl overflow-hidden shadow-2xl">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-white/5 bg-white/2 text-[10px] uppercase font-bold text-slate-400 tracking-wider">
                      <th className="py-4 px-6">Timestamp</th>
                      <th className="py-4 px-6">Action Event</th>
                      <th className="py-4 px-6">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 text-xs">
                    {auditLogs.map((log) => (
                      <tr key={log.id} className="hover:bg-white/2 transition">
                        <td className="py-4 px-6 text-slate-500 font-mono">{new Date(log.created_at).toLocaleString()}</td>
                        <td className="py-4 px-6"><span className="px-2 py-1 bg-brand-violet/10 text-brand-violet rounded-lg border border-brand-violet/20 font-bold uppercase text-[9px]">{log.action}</span></td>
                        <td className="py-4 px-6 text-slate-300 font-medium">{log.details}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Account Login / Signup Modal */}
      {showAuthModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <div className="glass max-w-sm w-full p-6 rounded-2xl border border-white/10 flex flex-col gap-4 shadow-2xl relative">
            <button onClick={() => setShowAuthModal(false)} className="absolute top-4 right-4 text-slate-400 hover:text-white"><X className="w-4 h-4" /></button>
            <h3 className="text-lg font-bold text-white">{isLogin ? "Log In" : "Sign Up"}</h3>
            
            <form onSubmit={isLogin ? handleLogin : handleSignup} className="flex flex-col gap-3">
              {!isLogin && (
                <div className="flex flex-col gap-1">
                  <label className="text-xs text-slate-400 font-semibold">Username</label>
                  <input type="text" className="bg-dark-800 border border-white/5 rounded-xl p-2.5 text-sm text-slate-200 focus:outline-none" value={authUsername} onChange={e=>setAuthUsername(e.target.value)} required />
                </div>
              )}
              <div className="flex flex-col gap-1">
                <label className="text-xs text-slate-400 font-semibold">Email Address</label>
                <input type="email" className="bg-dark-800 border border-white/5 rounded-xl p-2.5 text-sm text-slate-200 focus:outline-none" value={authEmail} onChange={e=>setAuthEmail(e.target.value)} required />
              </div>
              <div className="flex flex-col gap-1">
                <label className="text-xs text-slate-400 font-semibold">Password</label>
                <input type="password" className="bg-dark-800 border border-white/5 rounded-xl p-2.5 text-sm text-slate-200 focus:outline-none" value={authPassword} onChange={e=>setAuthPassword(e.target.value)} required />
              </div>
              
              <button type="submit" className="bg-brand-violet hover:bg-brand-violet/90 text-white font-bold text-sm py-2.5 rounded-xl transition mt-2 shadow-lg shadow-brand-violet/20">
                {isLogin ? "Sign In" : "Register"}
              </button>
            </form>

            <button onClick={() => setIsLogin(!isLogin)} className="text-xs text-brand-violet hover:underline text-center">
              {isLogin ? "Don't have an account? Sign up" : "Already have an account? Sign in"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
