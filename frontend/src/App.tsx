
import { useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Bell,
  ChevronDown,
  Clock3,
  LayoutDashboard,
  MessageSquare,
  Package,
  Search,
  Settings,
  ShieldCheck,
  Truck,
  Users,
  RefreshCw,
  Send,
} from 'lucide-react'

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  PieChart,
  Pie,
  Cell,
} from 'recharts'

import './App.css'

interface NDRRecord {
  ndr_id: string
  awb: string
  brand: string
  reason_code: string
  attempt_no: number
  attempted_at: string
  payment_mode: string
  preferred_language: string | null
}

interface NDRResponse {
  data: NDRRecord[]
  page: number
  per_page: number
  total: number
  next_page: number | null
}

interface ShipmentTimelineEvent {
  at: string
  event: string
}

interface ShipmentDetails {
  awb: string
  brand: string
  status: string
  payment_mode: string
  cod_amount: number
  next_attempt: {
    date?: string
    slot?: string
  } | string | null
  opted_out: boolean
  timeline: ShipmentTimelineEvent[]
}

interface ConversationRecord {
  conversation_id: string
  awb: string
  reason_code: string
  language: string
  state: string
  action: string
  customer_confirmed: boolean
  customer_opted_out: boolean
  reminder_count: number
  created_at: string
  updated_at: string
}

interface ConversationsResponse {
  data: ConversationRecord[]
  total: number
}

interface StartConversationResponse {
  conversation_id: string
  messages: { text: string }[]
}

interface CustomerMessageResponse {
  messages: { text: string }[]
}

interface ChatMessage {
  role: 'customer' | 'assistant'
  text: string
}

const trendData = [
  { day: 'Mon', received: 210, recovered: 142 },
  { day: 'Tue', received: 280, recovered: 190 },
  { day: 'Wed', received: 240, recovered: 165 },
  { day: 'Thu', received: 320, recovered: 230 },
  { day: 'Fri', received: 290, recovered: 215 },
  { day: 'Sat', received: 350, recovered: 270 },
  { day: 'Sun', received: 300, recovered: 238 },
]

const reasons = [
  { name: 'Customer unreachable', value: 42, color: '#4f7cff' },
  { name: 'Address issue', value: 25, color: '#20b89a' },
  { name: 'Customer refused', value: 18, color: '#f2a64a' },
  { name: 'COD not ready', value: 15, color: '#a78bfa' },
]

function formatReason(reason: string): string {
  const labels: Record<string, string> = {
    CUSTOMER_NOT_REACHABLE: 'Customer unreachable',
    ADDRESS_ISSUE: 'Address issue',
    FUTURE_DELIVERY_REQUESTED: 'Future delivery requested',
    CUSTOMER_REFUSED: 'Customer refused',
    COD_NOT_READY: 'COD not ready',
  }

  return labels[reason] ?? reason.replaceAll('_', ' ')
}

function formatLanguage(language: string | null): string {
  const labels: Record<string, string> = {
    en: 'English',
    hi: 'Hindi',
    hinglish: 'Hinglish',
    ta: 'Tamil',
    unknown: 'Unknown',
  }

  return language
    ? labels[language.toLowerCase()] ?? language
    : 'Unknown'
}

function formatTime(timestamp: string): string {
  const date = new Date(timestamp)

  if (Number.isNaN(date.getTime())) {
    return '—'
  }

  return date.toLocaleString('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function formatDateTime(timestamp: string): string {
  const date = new Date(timestamp)

  if (Number.isNaN(date.getTime())) {
    return 'Unknown'
  }

  return date.toLocaleString('en-IN', {
    timeZone: 'Asia/Kolkata',
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}

// Suggest responses based on the latest recovery-agent question.
function getSuggestedReplies(message: string): string[] {
  const text = message.toLowerCase()

  if (
    text.includes('available to receive') ||
    text.includes('available for delivery') ||
    text.includes('receive the delivery')
  ) {
    return [
      'Yes, I am available to receive the delivery.',
      'No, I am not available.',
    ]
  }

  if (
    text.includes('delivery_slot') ||
    text.includes('delivery slot') ||
    text.includes('preferred slot')
  ) {
    return ['morning', 'afternoon', 'evening']
  }

  if (
    text.includes('reply yes') ||
    text.includes('proposed resolution') ||
    text.includes('please reply yes') ||
    text.includes('confirm the resolution')
  ) {
    return ['YES', 'NO']
  }

  if (
    text.includes('payment_readiness') ||
    text.includes('payment ready') ||
    text.includes('prepaid')
  ) {
    return [
      'I am ready to pay COD.',
      'I prefer prepaid.',
    ]
  }

  if (
    text.includes('refusal_reason') ||
    text.includes('why did you refuse')
  ) {
    return [
      'I was unavailable.',
      'I no longer need the order.',
      'I refused by mistake.',
    ]
  }

  if (
    text.includes('delivery_intent') ||
    text.includes('still want the delivery')
  ) {
    return [
      'Yes, I want the delivery.',
      'No, I do not want the delivery.',
    ]
  }

  if (
    text.includes('availability') ||
    text.includes('available')
  ) {
    return [
      'Yes, I am available.',
      'No, I am not available.',
    ]
  }

  return []
}

function App() {
  const [activeNav, setActiveNav] = useState('Overview')
  const [search, setSearch] = useState('')

  const [ndrRecords, setNdrRecords] = useState<NDRRecord[]>([])
  const [totalNdr, setTotalNdr] = useState(0)
  const [currentPage, setCurrentPage] = useState(1)
  const [nextPage, setNextPage] = useState<number | null>(null)

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  const [selectedAwb, setSelectedAwb] = useState<string | null>(null)
  const [selectedShipment, setSelectedShipment] =
    useState<ShipmentDetails | null>(null)
  const [shipmentLoading, setShipmentLoading] = useState(false)
  const [shipmentError, setShipmentError] = useState('')

  const [conversations, setConversations] =
    useState<ConversationRecord[]>([])
  const [conversationTotal, setConversationTotal] = useState(0)
  const [conversationLoading, setConversationLoading] = useState(false)
  const [conversationError, setConversationError] = useState('')

  const [startingRecoveryAwb, setStartingRecoveryAwb] =
    useState<string | null>(null)

  const [recoveryNotice, setRecoveryNotice] = useState('')
  const [recoveryError, setRecoveryError] = useState('')

  const [activeConversationId, setActiveConversationId] =
    useState<string | null>(null)
  const [activeConversationAwb, setActiveConversationAwb] =
    useState('')

  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([])
  const [customerReply, setCustomerReply] = useState('')
  const [sendingReply, setSendingReply] = useState(false)

  // Load NDR records from the live TMS.
  useEffect(() => {
    let cancelled = false

    async function loadNdrEvents() {
      setLoading(true)
      setError('')

      try {
        const response = await fetch(
          `/api/ops/ndr?page=${currentPage}&per_page=50`
        )

        if (!response.ok) {
          throw new Error(`Backend returned HTTP ${response.status}`)
        }

        const result: NDRResponse = await response.json()

        if (!Array.isArray(result.data)) {
          throw new Error('Invalid NDR response received from backend')
        }

        if (!cancelled) {
          setNdrRecords(result.data)
          setTotalNdr(result.total)
          setNextPage(result.next_page)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : 'Unable to load NDR records'
          )
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    void loadNdrEvents()

    return () => {
      cancelled = true
    }
  }, [currentPage, refreshKey])

  // Load live conversation metadata.
  useEffect(() => {
    let cancelled = false

    async function loadConversations() {
      setConversationLoading(true)
      setConversationError('')

      try {
        const response = await fetch('/api/ops/conversations')

        if (!response.ok) {
          throw new Error(`Backend returned HTTP ${response.status}`)
        }

        const result: ConversationsResponse = await response.json()

        if (!Array.isArray(result.data)) {
          throw new Error('Invalid conversations response')
        }

        if (!cancelled) {
          setConversations(result.data)
          setConversationTotal(result.total)
        }
      } catch (err) {
        if (!cancelled) {
          setConversationError(
            err instanceof Error
              ? err.message
              : 'Unable to load conversations'
          )
        }
      } finally {
        if (!cancelled) {
          setConversationLoading(false)
        }
      }
    }

    void loadConversations()

    return () => {
      cancelled = true
    }
  }, [refreshKey])

  // Load shipment details when an NDR is opened.
  useEffect(() => {
    if (!selectedAwb) {
      setSelectedShipment(null)
      setShipmentError('')
      return
    }

    const awb = selectedAwb
    let cancelled = false

    async function loadShipment() {
      setShipmentLoading(true)
      setShipmentError('')
      setSelectedShipment(null)

      try {
        const response = await fetch(
          `/api/ops/shipments/${encodeURIComponent(awb)}`
        )

        if (!response.ok) {
          throw new Error(`Backend returned HTTP ${response.status}`)
        }

        const result: ShipmentDetails = await response.json()

        if (!cancelled) {
          setSelectedShipment(result)
        }
      } catch (err) {
        if (!cancelled) {
          setShipmentError(
            err instanceof Error
              ? err.message
              : 'Unable to load shipment details'
          )
        }
      } finally {
        if (!cancelled) {
          setShipmentLoading(false)
        }
      }
    }

    void loadShipment()

    return () => {
      cancelled = true
    }
  }, [selectedAwb])

  // Start a recovery conversation using the secure operations endpoint.
  async function startRecovery(awb: string) {
    if (startingRecoveryAwb) {
      return
    }

    setStartingRecoveryAwb(awb)
    setRecoveryError('')
    setRecoveryNotice('')
    setSelectedAwb(null)

    try {
      const response = await fetch('/api/ops/conversations', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ awb }),
      })

      const result = await response.json()

      if (!response.ok) {
        throw new Error(
          result.detail ?? `Backend returned HTTP ${response.status}`
        )
      }

      const data = result as StartConversationResponse

      setActiveConversationId(data.conversation_id)
      setActiveConversationAwb(awb)

      setChatMessages(
        data.messages.map(message => ({
          role: 'assistant',
          text: message.text,
        }))
      )

      setCustomerReply('')
      setRecoveryNotice(`Recovery conversation started for ${awb}.`)
      setActiveNav('Conversations')

      setRefreshKey(value => value + 1)
    } catch (err) {
      setRecoveryError(
        err instanceof Error
          ? err.message
          : 'Unable to start recovery conversation'
      )
    } finally {
      setStartingRecoveryAwb(null)
    }
  }

  // Submit a simulated customer response to the existing evaluation API.
  async function sendCustomerReply() {
    const text = customerReply.trim()

    if (!activeConversationId || !text || sendingReply) {
      return
    }

    setSendingReply(true)
    setRecoveryError('')

    try {
      const response = await fetch(
        `/api/eval/conversations/${encodeURIComponent(
          activeConversationId
        )}/messages`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ text }),
        }
      )

      const result: CustomerMessageResponse = await response.json()

      if (!response.ok) {
        throw new Error(
          (result as unknown as { detail?: string }).detail ??
            `Backend returned HTTP ${response.status}`
        )
      }

      setChatMessages(previous => [
        ...previous,
        { role: 'customer', text },
        ...result.messages.map(message => ({
          role: 'assistant' as const,
          text: message.text,
        })),
      ])

      setCustomerReply('')
      setRefreshKey(value => value + 1)
    } catch (err) {
      setRecoveryError(
        err instanceof Error
          ? err.message
          : 'Unable to process customer reply'
      )
    } finally {
      setSendingReply(false)
    }
  }

  const filteredShipments = ndrRecords.filter(item =>
    `${item.awb} ${item.reason_code} ${item.brand} ${item.payment_mode}`
      .toLowerCase()
      .includes(search.toLowerCase())
  )

  const latestAgentMessage = [...chatMessages]
    .reverse()
    .find(message => message.role === 'assistant')

  const suggestedReplies = latestAgentMessage
    ? getSuggestedReplies(latestAgentMessage.text)
    : []

  const navigation = [
    { label: 'Overview', icon: LayoutDashboard },
    {
      label: 'NDR Queue',
      icon: Package,
      count: totalNdr > 0 ? String(totalNdr) : undefined,
    },
    {
      label: 'Conversations',
      icon: MessageSquare,
      count: String(conversationTotal),
    },
    { label: 'Shipments', icon: Truck },
    { label: 'Customers', icon: Users },
  ]

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">
            <Activity size={23} />
          </div>

          <div>
            <div className="brand-name">
              dellivery<span>.</span>
            </div>
            <div className="brand-caption">
              NDR RESCUE PLATFORM
            </div>
          </div>
        </div>

        <div className="workspace-label">WORKSPACE</div>

        <div className="workspace">
          <div className="workspace-avatar">D</div>
          <div className="workspace-info">
            <strong>Demo Operations</strong>
            <span>Sandbox environment</span>
          </div>
          <ChevronDown size={15} />
        </div>

        <div className="nav-label">OPERATIONS</div>

        <nav className="navigation">
          {navigation.map(item => {
            const Icon = item.icon

            return (
              <button
                key={item.label}
                className={`nav-item ${
                  activeNav === item.label ? 'active' : ''
                }`}
                onClick={() => setActiveNav(item.label)}
              >
                <Icon size={18} />
                <span>{item.label}</span>

                {item.count && (
                  <span className="nav-count">{item.count}</span>
                )}
              </button>
            )
          })}
        </nav>

        <div className="nav-label tools-label">MANAGEMENT</div>

        <nav className="navigation">
          <button
            className={`nav-item ${
              activeNav === 'Analytics' ? 'active' : ''
            }`}
            onClick={() => setActiveNav('Analytics')}
          >
            <Activity size={18} />
            <span>Analytics</span>
          </button>

          <button
            className={`nav-item ${
              activeNav === 'Settings' ? 'active' : ''
            }`}
            onClick={() => setActiveNav('Settings')}
          >
            <Settings size={18} />
            <span>Settings</span>
          </button>
        </nav>

        <div className="sidebar-bottom">
          <div className="system-status">
            <span className="status-dot" />
            <div>
              <strong>System operational</strong>
              <small>Backend monitoring enabled</small>
            </div>
          </div>

          <div className="profile">
            <div className="profile-avatar">OP</div>
            <div>
              <strong>Operations Admin</strong>
              <small>Administrator</small>
            </div>
            <ChevronDown size={15} />
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <span>/</span> <strong>{activeNav}</strong>
          </div>

          <div className="top-actions">
            <div className="environment">
              <span />
              SANDBOX
            </div>

            <button
              className="icon-button"
              aria-label="Notifications"
            >
              <Bell size={19} />
              <i />
            </button>

            <div className="top-avatar">OP</div>
          </div>
        </header>

        <div className="page-content">
          <section className="page-heading">
            <div>
              <div className="eyebrow">
                OPERATIONS CENTER / SANDBOX ENVIRONMENT
              </div>

              <h1>
                {activeNav === 'Overview'
                  ? 'Operations overview'
                  : activeNav}
              </h1>

              <p>
                Monitor delivery exceptions, customer recovery and
                resolution performance.
              </p>
            </div>

            <button
              className="date-button"
              onClick={() => setRefreshKey(value => value + 1)}
              disabled={loading}
            >
              <RefreshCw size={15} />
              Refresh data
            </button>
          </section>

          <div className="demo-notice">
            <Activity size={16} />
            <span>
              <strong>Live TMS connection</strong> — NDR queue
              records are retrieved from the sandbox TMS API.
              Analytics are illustrative and not live.
            </span>
          </div>

          {/* Conversations page */}
          {activeNav === 'Conversations' ? (
            <section className="panel queue-panel">
              <div className="queue-heading">
                <div>
                  <h2>Customer conversations</h2>
                  <p>
                    Live conversation records from the recovery engine
                  </p>
                </div>

                <span className="chart-period">
                  {conversationTotal} TOTAL
                </span>
              </div>

              {conversationLoading && (
                <div className="empty-row">
                  Loading conversations...
                </div>
              )}

              {!conversationLoading && conversationError && (
                <div className="empty-row">
                  Unable to load conversations: {conversationError}
                </div>
              )}

              {!conversationLoading &&
                !conversationError &&
                conversations.length === 0 && (
                  <div className="empty-row">
                    <MessageSquare size={24} />
                    <p>No conversations have been started yet.</p>
                    <small>
                      Start recovery from the NDR Queue.
                    </small>
                  </div>
                )}

              {!conversationLoading &&
                !conversationError &&
                conversations.length > 0 && (
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>SHIPMENT / AWB</th>
                          <th>FAILURE REASON</th>
                          <th>LANGUAGE</th>
                          <th>STATE</th>
                          <th>ACTION</th>
                          <th>CONFIRMED</th>
                          <th>OPTED OUT</th>
                          <th>UPDATED</th>
                        </tr>
                      </thead>

                      <tbody>
                        {conversations.map(item => (
                          <tr key={item.conversation_id}>
                            <td>
                              <strong className="awb">
                                {item.awb}
                              </strong>
                            </td>

                            <td>{formatReason(item.reason_code)}</td>

                            <td>{formatLanguage(item.language)}</td>

                            <td>
                              {item.state.replaceAll('_', ' ')}
                            </td>

                            <td>
                              {item.action === 'none'
                                ? '—'
                                : item.action.replaceAll('_', ' ')}
                            </td>

                            <td>
                              {item.customer_confirmed ? 'Yes' : 'No'}
                            </td>

                            <td>
                              {item.customer_opted_out ? 'Yes' : 'No'}
                            </td>

                            <td className="time-cell">
                              {formatTime(item.updated_at)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

              {recoveryNotice && (
                <div
                  style={{
                    marginTop: '18px',
                    padding: '12px 16px',
                    borderRadius: '8px',
                    background: '#eaf8f2',
                    color: '#176b50',
                  }}
                >
                  {recoveryNotice}
                </div>
              )}

              {recoveryError && (
                <div
                  style={{
                    marginTop: '18px',
                    padding: '12px 16px',
                    borderRadius: '8px',
                    background: '#fff0f0',
                    color: '#a52b2b',
                  }}
                >
                  {recoveryError}
                </div>
              )}

              {/* Active customer conversation simulator */}
              {activeConversationId && (
                <div
                  style={{
                    marginTop: '24px',
                    padding: '20px',
                    border: '1px solid #e5e9f0',
                    borderRadius: '12px',
                    background: '#fff',
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: '12px',
                      flexWrap: 'wrap',
                    }}
                  >
                    <div>
                      <h2 style={{ margin: 0 }}>
                        Recovery conversation
                      </h2>
                      <p style={{ marginTop: '6px' }}>
                        AWB: {activeConversationAwb}
                      </p>
                    </div>

                    <span className="chart-period">
                      ACTIVE SESSION
                    </span>
                  </div>

                  {/* Chat history */}
                  <div
                    style={{
                      marginTop: '18px',
                      padding: '16px',
                      minHeight: '180px',
                      maxHeight: '360px',
                      overflowY: 'auto',
                      background: '#f5f7fb',
                      borderRadius: '10px',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '12px',
                    }}
                  >
                    {chatMessages.map((message, index) => (
                      <div
                        key={`${index}-${message.role}`}
                        style={{
                          alignSelf:
                            message.role === 'customer'
                              ? 'flex-end'
                              : 'flex-start',
                          maxWidth: '85%',
                          padding: '12px 14px',
                          borderRadius: '10px',
                          background:
                            message.role === 'customer'
                              ? '#e5edff'
                              : '#ffffff',
                          border: '1px solid #e2e7ef',
                          color: '#182238',
                          whiteSpace: 'pre-wrap',
                          overflowWrap: 'anywhere',
                        }}
                      >
                        <small
                          style={{
                            display: 'block',
                            marginBottom: '5px',
                            color: '#68758a',
                            fontWeight: 600,
                          }}
                        >
                          {message.role === 'customer'
                            ? 'CUSTOMER'
                            : 'RECOVERY AGENT'}
                        </small>

                        {message.text}
                      </div>
                    ))}
                  </div>

                  {/* Dynamic customer response selector */}
                  {suggestedReplies.length > 0 && (
                    <div
                      style={{
                        marginTop: '16px',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: '8px',
                      }}
                    >
                      <label
                        htmlFor="suggested-customer-reply"
                        style={{
                          fontSize: '13px',
                          fontWeight: 600,
                          color: '#46536a',
                        }}
                      >
                        Guided customer response
                      </label>

                      <select
                        id="suggested-customer-reply"
                        value=""
                        onChange={event => {
                          if (event.target.value) {
                            setCustomerReply(event.target.value)
                          }
                        }}
                        disabled={sendingReply}
                        style={{
                          width: '100%',
                          padding: '12px',
                          border: '1px solid #dce2ec',
                          borderRadius: '8px',
                          background: '#ffffff',
                          color: '#182238',
                          cursor: 'pointer',
                        }}
                      >
                        <option value="">
                          Select a suggested customer response
                        </option>

                        {suggestedReplies.map((reply, index) => (
                          <option
                            key={`${index}-${reply}`}
                            value={reply}
                          >
                            {reply}
                          </option>
                        ))}
                      </select>

                      <small
                        style={{
                          color: '#788397',
                          fontSize: '12px',
                        }}
                      >
                        Select a response to fill the message box.
                        Review it before sending.
                      </small>
                    </div>
                  )}

                  {/* Manual customer message input */}
                  <form
                    onSubmit={event => {
                      event.preventDefault()
                      void sendCustomerReply()
                    }}
                    style={{
                      display: 'flex',
                      gap: '10px',
                      marginTop: '14px',
                    }}
                  >
                    <input
                      value={customerReply}
                      onChange={event =>
                        setCustomerReply(event.target.value)
                      }
                      placeholder="Enter or edit simulated customer reply..."
                      disabled={sendingReply}
                      style={{
                        flex: 1,
                        minWidth: 0,
                        padding: '12px',
                        border: '1px solid #dce2ec',
                        borderRadius: '8px',
                      }}
                    />

                    <button
                      type="submit"
                      className="view-all"
                      disabled={
                        sendingReply || !customerReply.trim()
                      }
                    >
                      <Send size={14} />
                      {sendingReply ? 'Sending...' : 'Send Reply'}
                    </button>
                  </form>

                  <p
                    style={{
                      marginTop: '12px',
                      fontSize: '12px',
                      color: '#788397',
                    }}
                  >
                    Simulation only: messages are submitted to the
                    backend recovery engine. Selecting an option does
                    not execute a TMS action. Explicit customer
                    confirmation is required.
                  </p>
                </div>
              )}
            </section>
          ) : (
            <>
              {/* Dashboard metrics */}
              <section className="metrics-grid">
                <Metric
                  title="Total NDR events"
                  value={
                    loading
                      ? '...'
                      : totalNdr.toLocaleString('en-IN')
                  }
                  change="Live"
                  positive
                  icon={<Package size={19} />}
                  color="blue"
                  subtitle="TMS records"
                />

                <Metric
                  title="Recovery rate"
                  value="N/A"
                  change="Pending"
                  positive
                  icon={<ShieldCheck size={19} />}
                  color="green"
                  subtitle="Awaiting resolution data"
                />

                <Metric
                  title="Pending conversations"
                  value="N/A"
                  change="Pending"
                  positive
                  icon={<MessageSquare size={19} />}
                  color="purple"
                  subtitle="Conversation API required"
                />

                <Metric
                  title="Escalations"
                  value="N/A"
                  change="Pending"
                  positive={false}
                  icon={<AlertTriangle size={19} />}
                  color="orange"
                  subtitle="Operations data required"
                />
              </section>

              {/* Illustrative analytics */}
              <section className="analytics-grid">
                <div className="panel trend-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Recovery performance</h2>
                      <p>Illustrative weekly data — not live</p>
                    </div>

                    <span className="chart-period">DEMO</span>
                  </div>

                  <div className="chart-legend">
                    <span>
                      <i className="legend-blue" />
                      NDR received
                    </span>

                    <span>
                      <i className="legend-green" />
                      Recovered
                    </span>
                  </div>

                  <div className="trend-chart">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart
                        data={trendData}
                        margin={{
                          top: 12,
                          right: 10,
                          left: -22,
                          bottom: 0,
                        }}
                      >
                        <defs>
                          <linearGradient
                            id="receivedFill"
                            x1="0"
                            y1="0"
                            x2="0"
                            y2="1"
                          >
                            <stop
                              offset="0%"
                              stopColor="#4f7cff"
                              stopOpacity={0.2}
                            />
                            <stop
                              offset="95%"
                              stopColor="#4f7cff"
                              stopOpacity={0}
                            />
                          </linearGradient>

                          <linearGradient
                            id="recoveredFill"
                            x1="0"
                            y1="0"
                            x2="0"
                            y2="1"
                          >
                            <stop
                              offset="0%"
                              stopColor="#20b89a"
                              stopOpacity={0.2}
                            />
                            <stop
                              offset="95%"
                              stopColor="#20b89a"
                              stopOpacity={0}
                            />
                          </linearGradient>
                        </defs>

                        <CartesianGrid
                          stroke="#edf0f5"
                          strokeDasharray="3 4"
                          vertical={false}
                        />

                        <XAxis
                          dataKey="day"
                          tick={{ fill: '#8993a5', fontSize: 12 }}
                          axisLine={false}
                          tickLine={false}
                        />

                        <YAxis
                          tick={{ fill: '#8993a5', fontSize: 11 }}
                          axisLine={false}
                          tickLine={false}
                        />

                        <Tooltip />

                        <Area
                          type="monotone"
                          dataKey="received"
                          stroke="#4f7cff"
                          strokeWidth={2.5}
                          fill="url(#receivedFill)"
                        />

                        <Area
                          type="monotone"
                          dataKey="recovered"
                          stroke="#20b89a"
                          strokeWidth={2.5}
                          fill="url(#recoveredFill)"
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="panel reasons-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>NDR reason breakdown</h2>
                      <p>Illustrative distribution — not live</p>
                    </div>
                  </div>

                  <div className="reason-chart">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={reasons}
                          dataKey="value"
                          nameKey="name"
                          innerRadius={60}
                          outerRadius={86}
                          paddingAngle={4}
                          stroke="none"
                        >
                          {reasons.map(item => (
                            <Cell
                              key={item.name}
                              fill={item.color}
                            />
                          ))}
                        </Pie>

                        <Tooltip
                          formatter={value => `${value}%`}
                        />
                      </PieChart>
                    </ResponsiveContainer>

                    <div className="donut-center">
                      <strong>100%</strong>
                      <span>Demo events</span>
                    </div>
                  </div>

                  <div className="reason-legend">
                    {reasons.map(item => (
                      <div
                        className="reason-row"
                        key={item.name}
                      >
                        <span>
                          <i style={{ background: item.color }} />
                          {item.name}
                        </span>
                        <strong>{item.value}%</strong>
                      </div>
                    ))}
                  </div>
                </div>
              </section>

              {/* NDR queue */}
              <section className="panel queue-panel">
                <div className="queue-heading">
                  <div>
                    <h2>Recent NDR events</h2>
                    <p>Live delivery exceptions from the TMS</p>
                  </div>

                  <div className="queue-actions">
                    <div className="search-box">
                      <Search size={16} />

                      <input
                        value={search}
                        onChange={event =>
                          setSearch(event.target.value)
                        }
                        placeholder="Search AWB or reason..."
                      />
                    </div>

                    <button
                      className="view-all"
                      onClick={() => {
                        setActiveNav('NDR Queue')
                        setSearch('')
                      }}
                    >
                      View all
                      <ArrowUpRight size={15} />
                    </button>
                  </div>
                </div>

                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>SHIPMENT / AWB</th>
                        <th>FAILURE REASON</th>
                        <th>LANGUAGE</th>
                        <th>STATUS</th>
                        <th>UPDATED</th>
                        <th>ACTION</th>
                      </tr>
                    </thead>

                    <tbody>
                      {loading && (
                        <tr>
                          <td colSpan={6} className="empty-row">
                            Loading live NDR records...
                          </td>
                        </tr>
                      )}

                      {!loading && error && (
                        <tr>
                          <td colSpan={6} className="empty-row">
                            Unable to load NDR records: {error}
                          </td>
                        </tr>
                      )}

                      {!loading &&
                        !error &&
                        filteredShipments.map(item => (
                          <tr key={item.ndr_id}>
                            <td>
                              <strong className="awb">
                                {item.awb}
                              </strong>

                              <small>
                                {item.brand} · Attempt {item.attempt_no}
                              </small>
                            </td>

                            <td>{formatReason(item.reason_code)}</td>

                            <td>
                              {formatLanguage(item.preferred_language)}
                            </td>

                            <td>
                              <button
                                type="button"
                                className="status-pill info"
                                onClick={() =>
                                  setSelectedAwb(item.awb)
                                }
                                style={{
                                  cursor: 'pointer',
                                  border: 'none',
                                  font: 'inherit',
                                  backgroundColor: 'transparent',
                                }}
                              >
                                <Clock3 size={13} />
                                Open NDR
                              </button>
                            </td>

                            <td className="time-cell">
                              {formatTime(item.attempted_at)}
                            </td>

                            <td>
                              <button
                                type="button"
                                className="view-all"
                                disabled={startingRecoveryAwb !== null}
                                onClick={() =>
                                  void startRecovery(item.awb)
                                }
                                style={{
                                  opacity:
                                    startingRecoveryAwb === item.awb
                                      ? 0.6
                                      : 1,
                                  whiteSpace: 'nowrap',
                                }}
                              >
                                {startingRecoveryAwb === item.awb
                                  ? 'Starting...'
                                  : 'Start Recovery'}
                              </button>
                            </td>
                          </tr>
                        ))}

                      {!loading &&
                        !error &&
                        filteredShipments.length === 0 && (
                          <tr>
                            <td colSpan={6} className="empty-row">
                              No matching NDR records found.
                            </td>
                          </tr>
                        )}
                    </tbody>
                  </table>
                </div>

                <div className="table-footer">
                  <span>
                    Showing {filteredShipments.length} of{' '}
                    {totalNdr.toLocaleString('en-IN')} NDR records
                  </span>

                  <div
                    style={{
                      display: 'flex',
                      gap: '12px',
                      alignItems: 'center',
                    }}
                  >
                    <button
                      className="view-all"
                      disabled={currentPage === 1 || loading}
                      onClick={() =>
                        setCurrentPage(page =>
                          Math.max(1, page - 1)
                        )
                      }
                    >
                      Previous
                    </button>

                    <span>Page {currentPage}</span>

                    <button
                      className="view-all"
                      disabled={nextPage === null || loading}
                      onClick={() =>
                        setCurrentPage(nextPage ?? currentPage)
                      }
                    >
                      Next
                    </button>
                  </div>
                </div>
              </section>

              <footer className="footer">
                <span>© 2026 Dellivery NDR Rescue</span>

                <span>
                  AI-assisted delivery recovery
                  <b> • </b>
                  Sandbox environment
                </span>
              </footer>
            </>
          )}
        </div>
      </main>

      {/* Shipment details drawer */}
      {selectedAwb && (
        <div
          className="shipment-overlay"
          onClick={() => setSelectedAwb(null)}
        >
          <section
            className="shipment-drawer"
            role="dialog"
            aria-modal="true"
            aria-labelledby="shipment-title"
            onClick={event => event.stopPropagation()}
          >
            <div className="shipment-drawer-header">
              <div>
                <span className="eyebrow">SHIPMENT DETAILS</span>
                <h2 id="shipment-title">NDR recovery record</h2>
                <p>{selectedAwb}</p>
              </div>

              <button
                type="button"
                className="icon-button"
                aria-label="Close shipment details"
                onClick={() => setSelectedAwb(null)}
              >
                ×
              </button>
            </div>

            {shipmentLoading && (
              <div className="shipment-message">
                Loading shipment details...
              </div>
            )}

            {shipmentError && (
              <div className="shipment-error">
                Unable to load shipment: {shipmentError}
              </div>
            )}

            {selectedShipment && (
              <div className="shipment-drawer-body">
                <div className="shipment-status-card">
                  <span>SHIPMENT STATUS</span>
                  <strong>{selectedShipment.status}</strong>
                  <small>
                    {selectedShipment.brand} · {selectedShipment.awb}
                  </small>
                </div>

                <h3>Shipment overview</h3>

                <div className="shipment-detail-grid">
                  <div className="shipment-detail-item">
                    <span>Payment mode</span>
                    <strong>{selectedShipment.payment_mode}</strong>
                  </div>

                  <div className="shipment-detail-item">
                    <span>COD amount</span>
                    <strong>
                      ₹{selectedShipment.cod_amount.toLocaleString('en-IN')}
                    </strong>
                  </div>

                  <div className="shipment-detail-item">
                    <span>Customer opt-out</span>
                    <strong>
                      {selectedShipment.opted_out ? 'Yes' : 'No'}
                    </strong>
                  </div>

                  <div className="shipment-detail-item">
                    <span>Next attempt</span>
                    <strong>
                      {selectedShipment.next_attempt
                        ? typeof selectedShipment.next_attempt === 'string'
                          ? selectedShipment.next_attempt
                          : [
                              selectedShipment.next_attempt.date,
                              selectedShipment.next_attempt.slot,
                            ]
                              .filter(Boolean)
                              .join(' · ') || 'Not scheduled'
                        : 'Not scheduled'}
                    </strong>
                  </div>
                </div>

                <h3>Delivery timeline</h3>

                {selectedShipment.timeline.length === 0 ? (
                  <p className="shipment-message">
                    No timeline events available.
                  </p>
                ) : (
                  <div className="shipment-timeline">
                    {selectedShipment.timeline.map((event, index) => (
                      <div
                        className="shipment-timeline-item"
                        key={`${event.at}-${index}`}
                      >
                        <span className="timeline-dot" />

                        <div>
                          <strong>
                            {event.event.replaceAll('_', ' ')}
                          </strong>

                          <small>
                            {formatDateTime(event.at)}
                          </small>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                <p className="shipment-privacy-note">
                  Customer contact and address information are intentionally
                  excluded from this operations view.
                </p>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  )
}

function Metric({
  title,
  value,
  change,
  positive,
  icon,
  color,
  subtitle,
}: {
  title: string
  value: string
  change: string
  positive: boolean
  icon: React.ReactNode
  color: string
  subtitle: string
}) {
  return (
    <div className="metric-card">
      <div className="metric-top">
        <span>{title}</span>
        <div className={`metric-icon ${color}`}>
          {icon}
        </div>
      </div>

      <div className="metric-value">{value}</div>

      <div className="metric-bottom">
        <span
          className={
            positive ? 'change positive' : 'change negative'
          }
        >
          {positive ? (
            <ArrowUpRight size={14} />
          ) : (
            <ArrowDownRight size={14} />
          )}
          {change}
        </span>

        <span className="metric-subtitle">{subtitle}</span>
      </div>
    </div>
  )
}

export default App
