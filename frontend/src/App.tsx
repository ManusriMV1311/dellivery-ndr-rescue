
import { useEffect, useMemo, useState } from 'react'
import {
  Activity, AlertCircle, ArrowRight, BarChart3, CheckCircle2,
  ChevronLeft, ChevronRight, CircleHelp, Clock3, Compass, Filter,
  LayoutDashboard, MessageCircle, Package, RefreshCw, Search, Send,
  Settings2, ShieldCheck, Truck, Users, X
} from 'lucide-react'
import './App.css'

type NDR = {
  ndr_id: string
  awb: string
  brand: string
  reason_code: string
  attempt_no: number
  attempted_at: string
  payment_mode: string
  preferred_language: string | null
}

type Shipment = {
  awb: string
  brand: string
  status: string
  payment_mode: string
  cod_amount: number
  next_attempt: { date?: string; slot?: string } | string | null
  opted_out: boolean
  timeline: { at: string; event: string }[]
}

type Conversation = {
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

type ChatMessage = {
  role: 'assistant' | 'customer'
  text: string
  timestamp?: string
}

type Page =
  | 'Overview'
  | 'NDR Queue'
  | 'Recovery Center'
  | 'Shipments'
  | 'Analytics'
  | 'Customers'
  | 'Settings & Help'

const reasons = [
  'CUSTOMER_NOT_REACHABLE',
  'ADDRESS_ISSUE',
  'FUTURE_DELIVERY_REQUESTED',
  'CUSTOMER_REFUSED',
  'COD_NOT_READY'
]

const reasonLabels: Record<string, string> = {
  CUSTOMER_NOT_REACHABLE: 'Customer unreachable',
  ADDRESS_ISSUE: 'Address issue',
  FUTURE_DELIVERY_REQUESTED: 'Future delivery requested',
  CUSTOMER_REFUSED: 'Customer refused',
  COD_NOT_READY: 'COD not ready'
}

const reasonName = (s: string) =>
  reasonLabels[s] ?? s.replaceAll('_', ' ')

const languageLabels: Record<string, string> = {
  en: 'English',
  hi: 'Hindi',
  ta: 'Tamil',
  hinglish: 'Hinglish',
  unknown: 'Unknown'
}

const langName = (s: string | null) =>
  languageLabels[s ?? 'unknown'] ?? s ?? 'Unspecified'

const stateName = (s: string) =>
  s.replaceAll('_', ' ').toLowerCase().replace(/\b\w/g, c => c.toUpperCase())

const dateText = (s: string) => {
  const d = new Date(s)
  return Number.isNaN(d.getTime())
    ? '—'
    : d.toLocaleString('en-IN', {
        timeZone: 'Asia/Kolkata',
        dateStyle: 'medium',
        timeStyle: 'short'
      })
}

const nav: { name: Page; icon: typeof LayoutDashboard; group: string }[] = [
  { name: 'Overview', icon: LayoutDashboard, group: 'WORKSPACE' },
  { name: 'NDR Queue', icon: Package, group: 'WORKSPACE' },
  { name: 'Recovery Center', icon: MessageCircle, group: 'WORKSPACE' },
  { name: 'Shipments', icon: Truck, group: 'WORKSPACE' },
  { name: 'Analytics', icon: BarChart3, group: 'INSIGHTS' },
  { name: 'Customers', icon: Users, group: 'INSIGHTS' },
  { name: 'Settings & Help', icon: Settings2, group: 'SYSTEM' }
]

type TourStep = {
  page: Page
  target: string
  title: string
  body: string
}

const tour: TourStep[] = [
  {
    page: 'Overview',
    target: '[data-tour="overview-nav"]',
    title: 'Overview',
    body: 'Return to this workspace snapshot at any time. It brings together delivery exceptions and recovery activity.'
  },
  {
    page: 'Overview',
    target: '[data-tour="refresh"]',
    title: 'Refresh live data',
    body: 'Reload the latest NDR and conversation records from the connected sandbox TMS and backend.'
  },
  {
    page: 'Overview',
    target: '[data-tour="sandbox-notice"]',
    title: 'Connection and sandbox status',
    body: 'This banner distinguishes live sandbox TMS reads from the simulated customer channel. No WhatsApp messages are sent.'
  },
  {
    page: 'Overview',
    target: '[data-tour="ndr-kpi"]',
    title: 'NDR events',
    body: 'The total number of NDR events reported by the TMS. Use this to understand the current exception workload.'
  },
  {
    page: 'Overview',
    target: '[data-tour="sessions-kpi"]',
    title: 'Recovery sessions',
    body: 'Counts recovery sessions currently held in backend memory. These are not historical or permanent records.'
  },
  {
    page: 'Overview',
    target: '[data-tour="confirmation-kpi"]',
    title: 'Awaiting confirmation',
    body: 'These sessions require a customer decision. An operator must not treat silence or ambiguity as consent.'
  },
  {
    page: 'Overview',
    target: '[data-tour="escalated-kpi"]',
    title: 'Escalated sessions',
    body: 'Highlights cases that need human operator attention rather than automated recovery.'
  },
  {
    page: 'Overview',
    target: '[data-tour="reason-breakdown"]',
    title: 'NDR reason breakdown',
    body: 'Shows the reason mix for the records on the currently loaded page only—not the entire TMS dataset.'
  },
  {
    page: 'Overview',
    target: '[data-tour="conversation-states"]',
    title: 'Conversation states',
    body: 'Shows how active in-memory recovery sessions are distributed across workflow states.'
  },
  {
    page: 'Overview',
    target: '[data-tour="recent-events"]',
    title: 'Recent NDR events',
    body: 'Review recent failed delivery attempts. Open a shipment for details or start a recovery workflow.'
  },
  {
    page: 'NDR Queue',
    target: '[data-tour="ndr-nav"]',
    title: 'NDR Queue',
    body: 'Open the paginated exception queue returned by the sandbox TMS.'
  },
  {
    page: 'NDR Queue',
    target: '[data-tour="ndr-search"]',
    title: 'Search NDR records',
    body: 'Find records by AWB, brand or delivery failure reason. Search applies to the records currently loaded.'
  },
  {
    page: 'NDR Queue',
    target: '[data-tour="reason-filter"]',
    title: 'Filter by failure reason',
    body: 'Narrow the queue to a specific delivery exception such as address issue or customer unreachable.'
  },
  {
    page: 'NDR Queue',
    target: '[data-tour="language-filter"]',
    title: 'Filter by language',
    body: 'Filter records by the preferred customer language where that information is available.'
  },
  {
    page: 'NDR Queue',
    target: '[data-tour="ndr-table"]',
    title: 'Review an NDR record',
    body: 'Each row shows shipment identity, failure reason, language, payment mode and attempt time. Select the AWB or Details to inspect shipment information.'
  },
  {
    page: 'NDR Queue',
    target: '[data-tour="pagination"]',
    title: 'Move between pages',
    body: 'Use Previous and Next to navigate the paginated TMS results.'
  },
  {
    page: 'Recovery Center',
    target: '[data-tour="recovery-nav"]',
    title: 'Recovery Center',
    body: 'This is the workspace for reviewing and managing recovery sessions.'
  },
  {
    page: 'Recovery Center',
    target: '[data-tour="session-list"]',
    title: 'Recovery sessions',
    body: 'Select a session to inspect its current workflow state. Message transcripts are not persisted by this prototype.'
  },
  {
    page: 'Recovery Center',
    target: '[data-tour="chat-head"]',
    title: 'Active recovery',
    body: 'Check the AWB and current workflow state before responding. Customer messages are simulated in this prototype.'
  },
  {
    page: 'Recovery Center',
    target: '[data-tour="transcript"]',
    title: 'Conversation transcript',
    body: 'Customer replies and agent prompts appear here during the active session. Do not infer consent from unclear replies.'
  },
  {
    page: 'Recovery Center',
    target: '[data-tour="suggestions"]',
    title: 'Suggested replies',
    body: 'Use these shortcuts to populate common simulated customer responses. Review the wording before sending.'
  },
  {
    page: 'Recovery Center',
    target: '[data-tour="composer"]',
    title: 'Send a customer response',
    body: 'Enter a simulated customer reply and submit it to the backend workflow engine. This does not send a real message.'
  },
  {
    page: 'Recovery Center',
    target: '[data-tour="session-facts"]',
    title: 'Confirmation and safety state',
    body: 'Check confirmation, opt-out and reminder status. A TMS action requires explicit customer confirmation.'
  },
  {
    page: 'Shipments',
    target: '[data-tour="shipments-nav"]',
    title: 'Shipments',
    body: 'Open shipment lookup to inspect privacy-safe delivery information.'
  },
  {
    page: 'Shipments',
    target: '[data-tour="shipment-search"]',
    title: 'Find a shipment',
    body: 'Enter the airway bill number (AWB) and retrieve its current sandbox shipment details.'
  },
  {
    page: 'Analytics',
    target: '[data-tour="analytics-nav"]',
    title: 'Analytics',
    body: 'Review available operational snapshots. Metrics are limited to data exposed by the current APIs.'
  },
  {
    page: 'Analytics',
    target: '[data-tour="analytics-kpis"]',
    title: 'Operational metrics',
    body: 'These cards show loaded-page and in-memory session counts. Historical trends and verified recovery rates are intentionally not fabricated.'
  },
  {
    page: 'Analytics',
    target: '[data-tour="analytics-reasons"]',
    title: 'Reason distribution',
    body: 'Understand the mix of NDR reasons in the currently loaded page.'
  },
  {
    page: 'Analytics',
    target: '[data-tour="analytics-limits"]',
    title: 'Analytics limitations',
    body: 'Historical trends, revenue saved and cost avoidance are not available from the current API.'
  },
  {
    page: 'Customers',
    target: '[data-tour="customers-nav"]',
    title: 'Customers',
    body: 'This view summarizes language and delivery-reason mix from loaded NDR records; it is not a customer PII directory.'
  },
  {
    page: 'Customers',
    target: '[data-tour="customer-language"]',
    title: 'Language distribution',
    body: 'See the preferred-language mix in the current NDR page to understand communication needs.'
  },
  {
    page: 'Customers',
    target: '[data-tour="customer-reasons"]',
    title: 'Delivery reasons',
    body: 'Compare the delivery exception reasons associated with the currently loaded records.'
  },
  {
    page: 'Settings & Help',
    target: '[data-tour="settings-nav"]',
    title: 'Settings & Help',
    body: 'Find the product tour and review the prototype’s safety and capability boundaries.'
  },
  {
    page: 'Settings & Help',
    target: '[data-tour="replay-tour"]',
    title: 'Replay the product tour',
    body: 'Restart this walkthrough whenever you need help learning the workspace.'
  },
  {
    page: 'Settings & Help',
    target: '[data-tour="safety-boundaries"]',
    title: 'Safety and prototype boundaries',
    body: 'Review confirmation requirements, opt-out behavior, simulated messaging and current persistence limitations.'
  }
]

export default function App() {
  const [page, setPage] = useState<Page>('Overview')
  const [ndr, setNdr] = useState<NDR[]>([])
  const [total, setTotal] = useState(0)
  const [pg, setPg] = useState(1)
  const [next, setNext] = useState<number | null>(null)

  const [convs, setConvs] = useState<Conversation[]>([])
  const [loading, setLoading] = useState(true)
  const [convLoading, setConvLoading] = useState(true)
  const [error, setError] = useState('')
  const [convError, setConvError] = useState('')
  const [refresh, setRefresh] = useState(0)

  const [search, setSearch] = useState('')
  const [reasonFilter, setReasonFilter] = useState('ALL')
  const [langFilter, setLangFilter] = useState('ALL')

  const [awb, setAwb] = useState('')
  const [shipment, setShipment] = useState<Shipment | null>(null)
  const [shipLoading, setShipLoading] = useState(false)
  const [shipError, setShipError] = useState('')
  const [lookup, setLookup] = useState('')

  const [starting, setStarting] = useState('')
  const [activeId, setActiveId] = useState('')
  const [activeAwb, setActiveAwb] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [reply, setReply] = useState('')
  const [sending, setSending] = useState(false)
  const [notice, setNotice] = useState('')
  const [actionError, setActionError] = useState('')

  const [tourOpen, setTourOpen] = useState(false)
  const [tourStep, setTourStep] = useState(0)
  const [tourRect, setTourRect] = useState<DOMRect | null>(null)

  useEffect(() => {
    let stop = false
    setLoading(true)
    setError('')

    fetch(`/api/ops/ndr?page=${pg}&per_page=50`)
      .then(async r => {
        if (!r.ok) throw Error(`NDR request failed: HTTP ${r.status}`)
        return r.json()
      })
      .then(d => {
        if (!stop) {
          setNdr(d.data)
          setTotal(d.total)
          setNext(d.next_page)
        }
      })
      .catch(e => {
        if (!stop) setError(e.message)
      })
      .finally(() => {
        if (!stop) setLoading(false)
      })

    return () => {
      stop = true
    }
  }, [pg, refresh])

  useEffect(() => {
    let stop = false
    setConvLoading(true)
    setConvError('')

    fetch('/api/ops/conversations')
      .then(async r => {
        if (!r.ok) throw Error(`Conversation request failed: HTTP ${r.status}`)
        return r.json()
      })
      .then(d => {
        if (!stop) setConvs(d.data ?? [])
      })
      .catch(e => {
        if (!stop) setConvError(e.message)
      })
      .finally(() => {
        if (!stop) setConvLoading(false)
      })

    return () => {
      stop = true
    }
  }, [refresh])

  useEffect(() => {
    if (!awb) {
      setShipment(null)
      return
    }

    let stop = false
    setShipLoading(true)
    setShipError('')

    fetch(`/api/ops/shipments/${encodeURIComponent(awb)}`)
      .then(async r => {
        if (!r.ok) {
          const d = await r.json().catch(() => ({}))
          throw Error(d.detail ?? `Shipment request failed: HTTP ${r.status}`)
        }
        return r.json()
      })
      .then(d => {
        if (!stop) setShipment(d)
      })
      .catch(e => {
        if (!stop) setShipError(e.message)
      })
      .finally(() => {
        if (!stop) setShipLoading(false)
      })

    return () => {
      stop = true
    }
  }, [awb])

  useEffect(() => {
    if (!localStorage.getItem('dellivery-tour-seen')) {
      setTourOpen(true)
    }
  }, [])

  const filtered = useMemo(
    () =>
      ndr.filter(
        x =>
          `${x.awb} ${x.brand} ${x.reason_code}`
            .toLowerCase()
            .includes(search.toLowerCase()) &&
          (reasonFilter === 'ALL' || x.reason_code === reasonFilter) &&
          (langFilter === 'ALL' ||
            (x.preferred_language ?? 'unknown') === langFilter)
      ),
    [ndr, search, reasonFilter, langFilter]
  )

  const reasonCounts = reasons.map(code => ({
    code,
    count: ndr.filter(x => x.reason_code === code).length
  }))

  const states = Object.entries(
    convs.reduce<Record<string, number>>(
      (a, c) => ({ ...a, [c.state]: (a[c.state] ?? 0) + 1 }),
      {}
    )
  )

  const active = convs.find(c => c.conversation_id === activeId)
  const latest = [...messages].reverse().find(m => m.role === 'assistant')

  const suggestions: { label: string; value: string }[] =
    active?.state === 'AWAITING_CONFIRMATION'
      ? [
          { label: 'YES', value: 'YES' },
          { label: 'NO', value: 'NO' }
        ]
      : active?.reason_code === 'CUSTOMER_NOT_REACHABLE' &&
          active?.state === 'AWAITING_CUSTOMER'
        ? ({
            hi: [
              { label: 'हाँ, मैं डिलीवरी प्राप्त कर सकता/सकती हूँ', value: 'I am available to receive the delivery.' },
              { label: 'नहीं, मैं उपलब्ध नहीं हूँ', value: 'I am not available.' }
            ],
            ta: [
              { label: 'ஆம், நான் டெலிவரியைப் பெறத் தயாராக உள்ளேன்', value: 'I am available to receive the delivery.' },
              { label: 'இல்லை, நான் இப்போது கிடைக்கவில்லை', value: 'I am not available.' }
            ],
            hinglish: [
              { label: 'Haan, main delivery receive kar sakta/sakti hoon', value: 'I am available to receive the delivery.' },
              { label: 'Nahi, main available nahi hoon', value: 'I am not available.' }
            ]
          }[active.language] ?? [
            { label: 'Yes, I am available to receive the delivery.', value: 'I am available to receive the delivery.' },
            { label: 'No, I am not available.', value: 'I am not available.' }
          ])
        : active?.state === 'COLLECTING_DETAILS' && latest &&
            /date|slot|when|delivery time/i.test(latest.text)
          ? [
              { label: 'Tomorrow morning', value: 'Tomorrow morning' },
              { label: 'Tomorrow afternoon', value: 'Tomorrow afternoon' },
              { label: 'Tomorrow evening', value: 'Tomorrow evening' }
            ]
          : []

  async function openConversation(conversationId: string, awbValue: string) {
    setActiveId(conversationId)
    setActiveAwb(awbValue)
    setNotice('')
    setMessages([])
    setReply('')
    setActionError('')

    try {
      const r = await fetch(
        `/api/ops/conversations/${encodeURIComponent(conversationId)}`
      )
      const d = await r.json()

      if (!r.ok) throw Error(d.detail ?? `HTTP ${r.status}`)

      setMessages(
        (d.messages ?? []).map((m: {
          role: 'assistant' | 'customer'
          text: string
          timestamp?: string
        }) => ({
          role: m.role,
          text: m.text,
          timestamp: m.timestamp
        }))
      )
      setPage('Recovery Center')
    } catch (e) {
      setActionError(
        e instanceof Error ? e.message : 'Unable to load conversation transcript'
      )
    }
  }

  async function start(awbValue: string) {
    if (starting) return

    setStarting(awbValue)
    setActionError('')

    try {
      const r = await fetch('/api/ops/conversations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ awb: awbValue })
      })

      const d = await r.json()

      if (!r.ok) throw Error(d.detail ?? `HTTP ${r.status}`)

      setActiveId(d.conversation_id)
      setActiveAwb(awbValue)
      setMessages(
        (d.messages ?? []).map((m: { text: string }) => ({
          role: 'assistant' as const,
          text: m.text
        }))
      )
      setReply('')
      setPage('Recovery Center')
      setNotice(`Recovery simulation started for ${awbValue}.`)
      setRefresh(v => v + 1)
    } catch (e) {
      setActionError(
        e instanceof Error ? e.message : 'Unable to start recovery'
      )
    } finally {
      setStarting('')
    }
  }

  async function send() {
    const text = reply.trim()
    if (!text || !activeId || sending) return

    setSending(true)
    setActionError('')

    try {
      const r = await fetch(
        `/api/eval/conversations/${encodeURIComponent(activeId)}/messages`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text })
        }
      )

      const d = await r.json()

      if (!r.ok) throw Error(d.detail ?? `HTTP ${r.status}`)

      setMessages(p => [
        ...p,
        { role: 'customer', text },
        ...(d.messages ?? []).map((m: { text: string }) => ({
          role: 'assistant' as const,
          text: m.text
        }))
      ])

      setReply('')
      setRefresh(v => v + 1)
    } catch (e) {
      setActionError(
        e instanceof Error ? e.message : 'Unable to send reply'
      )
    } finally {
      setSending(false)
    }
  }

  function openTour() {
    setTourStep(0)
    setPage(tour[0].page)
    setTourOpen(true)
  }

  function closeTour() {
    setTourOpen(false)
    setTourRect(null)
    localStorage.setItem('dellivery-tour-seen', 'yes')
  }

  function moveTour(step: number) {
    const nextStep = Math.max(0, Math.min(tour.length - 1, step))
    setTourStep(nextStep)
    setPage(tour[nextStep].page)
  }

  useEffect(() => {
    if (!tourOpen) return

    let frame = 0
    let attempts = 0

    const locate = () => {
      const el = document.querySelector(tour[tourStep].target)

      if (el) {
        el.scrollIntoView({
          block: 'nearest',
          inline: 'nearest',
          behavior: 'smooth'
        })

        requestAnimationFrame(() => {
          setTourRect(el.getBoundingClientRect())
        })
        return
      }

      if (attempts++ < 8) {
        frame = requestAnimationFrame(locate)
      } else {
        setTourRect(null)
      }
    }

    const timer = window.setTimeout(locate, 140)

    const onMove = () => {
      const el = document.querySelector(tour[tourStep].target)
      if (el) setTourRect(el.getBoundingClientRect())
    }

    window.addEventListener('resize', onMove)
    window.addEventListener('scroll', onMove, true)

    return () => {
      window.clearTimeout(timer)
      cancelAnimationFrame(frame)
      window.removeEventListener('resize', onMove)
      window.removeEventListener('scroll', onMove, true)
    }
  }, [tourOpen, tourStep, page])

  function shipmentLookup(e: React.FormEvent) {
    e.preventDefault()
    if (lookup.trim()) {
      setAwb(lookup.trim().toUpperCase())
    }
  }

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Activity /></div>
          <div>
            <b>dellivery<span>.</span></b>
            <small>NDR RESCUE PLATFORM</small>
          </div>
        </div>

        <div className="workspace">
          <b>D</b>
          <div>
            <strong>Demo Operations</strong>
            <small>Sandbox workspace</small>
          </div>
          <i />
        </div>

        {['WORKSPACE', 'INSIGHTS', 'SYSTEM'].map(g => (
          <div className="nav-group" key={g}>
            <label>{g}</label>

            {nav.filter(n => n.group === g).map(n => {
              const Icon = n.icon

              const tourKey =
                n.name === 'Overview' ? 'overview' :
                n.name === 'NDR Queue' ? 'ndr' :
                n.name === 'Recovery Center' ? 'recovery' :
                n.name === 'Shipments' ? 'shipments' :
                n.name === 'Analytics' ? 'analytics' :
                n.name === 'Customers' ? 'customers' : 'settings'

              return (
                <button
                  key={n.name}
                  className={page === n.name ? 'active' : ''}
                  onClick={() => setPage(n.name)}
                  data-tour={`${tourKey}-nav`}
                >
                  <Icon size={17} />
                  <span>{n.name}</span>
                  {n.name === 'NDR Queue' && (
                    <em>{total.toLocaleString('en-IN')}</em>
                  )}
                </button>
              )
            })}
          </div>
        ))}

        <div className="sidebar-bottom">
          <ShieldCheck size={17} />
          <div>
            <b>Sandbox connected</b>
            <small>Live TMS reads enabled</small>
          </div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <span>Workspace</span> / <b>{page}</b>
          </div>

          <div className="top-actions">
            <span className="sandbox">● SANDBOX</span>
            <button onClick={openTour}>
              <CircleHelp size={16} /> Help
            </button>
            <b className="avatar">OP</b>
          </div>
        </header>

        <div className="content">
          <div className="heading">
            <div>
              <small>DELIVERY OPERATIONS / SANDBOX ENVIRONMENT</small>
              <h1>{page}</h1>
              <p>
                {page === 'Overview'
                  ? 'A clear view of delivery exceptions and recovery activity.'
                  : page === 'NDR Queue'
                    ? 'Review failed delivery attempts and initiate recovery.'
                    : page === 'Recovery Center'
                      ? 'Manage recovery workflows and simulated customer responses.'
                      : page === 'Shipments'
                        ? 'Look up shipment status and delivery timeline.'
                        : page === 'Analytics'
                          ? 'Current operational snapshots from available records.'
                          : page === 'Customers'
                            ? 'Language and delivery-reason mix in the loaded NDR page.'
                            : 'Guidance and prototype information.'}
              </p>
            </div>

            <button
              data-tour="refresh"
              className="btn secondary"
              onClick={() => setRefresh(v => v + 1)}
            >
              <RefreshCw size={15} /> Refresh
            </button>
          </div>

          <div className="notice" data-tour="sandbox-notice">
            <Activity size={17} />
            <div>
              <b>Sandbox TMS connected.</b> NDR and shipment data are read from
              the sandbox TMS. Customer chat is simulated; no WhatsApp messages
              are sent.
            </div>
          </div>

          {page === 'Overview' && (
            <>
              <div className="kpis">
                <Kpi
                  tour="ndr-kpi"
                  label="NDR events"
                  value={loading ? '…' : total.toLocaleString('en-IN')}
                  sub="Total reported by TMS"
                  icon={<Package />}
                />
                <Kpi
                  tour="sessions-kpi"
                  label="Recovery sessions"
                  value={String(convs.length)}
                  sub="In-memory demo sessions"
                  icon={<MessageCircle />}
                />
                <Kpi
                  tour="confirmation-kpi"
                  label="Awaiting confirmation"
                  value={String(convs.filter(c => c.state === 'AWAITING_CONFIRMATION').length)}
                  sub="Customer decision required"
                  icon={<Clock3 />}
                />
                <Kpi
                  tour="escalated-kpi"
                  label="Escalated"
                  value={String(convs.filter(c => c.state === 'ESCALATED').length)}
                  sub="Operator attention"
                  icon={<AlertCircle />}
                />
              </div>

              <div className="two-col">
                <section className="panel" data-tour="reason-breakdown">
                  <PanelTitle
                    title="NDR reason breakdown"
                    subtitle={`Current loaded page · ${ndr.length} records`}
                  />
                  {reasonCounts.map(r => (
                    <Bar
                      key={r.code}
                      label={reasonName(r.code)}
                      count={r.count}
                      max={ndr.length}
                    />
                  ))}
                  <small className="muted">
                    Snapshot of the current page, not full-dataset analytics.
                  </small>
                </section>

                <section className="panel" data-tour="conversation-states">
                  <PanelTitle
                    title="Conversation states"
                    subtitle="Current in-memory sessions"
                  />

                  {convLoading ? (
                    <Loading />
                  ) : convError ? (
                    <ErrorBox text={convError} />
                  ) : states.length ? (
                    states.map(([s, n]) => (
                      <div className="state-row" key={s}>
                        <i className={s.toLowerCase()} />
                        {stateName(s)}
                        <b>{n}</b>
                      </div>
                    ))
                  ) : (
                    <Empty
                      title="No recovery sessions"
                      text="Start recovery from the NDR queue."
                    />
                  )}

                  <button
                    className="link"
                    onClick={() => setPage('Recovery Center')}
                  >
                    Open Recovery Center <ArrowRight size={14} />
                  </button>
                </section>
              </div>

              <section className="panel table-panel" data-tour="recent-events">
                <PanelTitle
                  title="Recent NDR events"
                  subtitle="Latest records from current TMS page"
                />
                <NdrTable
                  rows={ndr.slice(0, 8)}
                  loading={loading}
                  error={error}
                  onDetails={setAwb}
                  onStart={start}
                  starting={starting}
                />
              </section>
            </>
          )}

          {page === 'NDR Queue' && (
            <section className="panel table-panel">
              <div className="filters">
                <div className="search" data-tour="ndr-search">
                  <Search size={16} />
                  <input
                    value={search}
                    onChange={e => setSearch(e.target.value)}
                    placeholder="Search AWB, brand or reason"
                  />
                </div>

                <label data-tour="reason-filter">
                  <Filter size={14} />
                  <select
                    value={reasonFilter}
                    onChange={e => setReasonFilter(e.target.value)}
                  >
                    <option value="ALL">All reasons</option>
                    {reasons.map(r => (
                      <option key={r} value={r}>{reasonName(r)}</option>
                    ))}
                  </select>
                </label>

                <label data-tour="language-filter">
                  <Users size={14} />
                  <select
                    value={langFilter}
                    onChange={e => setLangFilter(e.target.value)}
                  >
                    <option value="ALL">All languages</option>
                    {['en', 'hi', 'ta', 'unknown'].map(l => (
                      <option key={l} value={l}>{langName(l)}</option>
                    ))}
                  </select>
                </label>
              </div>

              <div data-tour="ndr-table">
                <NdrTable
                  rows={filtered}
                  loading={loading}
                  error={error}
                  onDetails={setAwb}
                  onStart={start}
                  starting={starting}
                />
              </div>

              <div className="pagination" data-tour="pagination">
                <span>
                  Page {pg} · {filtered.length} shown · {total.toLocaleString('en-IN')} total
                </span>
                <div>
                  <button
                    disabled={pg === 1 || loading}
                    onClick={() => setPg(p => p - 1)}
                  >
                    <ChevronLeft size={14} /> Previous
                  </button>
                  <button
                    disabled={!next || loading}
                    onClick={() => setPg(next ?? pg)}
                  >
                    Next <ChevronRight size={14} />
                  </button>
                </div>
              </div>
            </section>
          )}

          {page === 'Recovery Center' && (
            <div className="recovery">
              <section className="panel sessions" data-tour="session-list">
                <PanelTitle
                  title="Recovery sessions"
                  subtitle={`${convs.length} in-memory sessions`}
                />

                {convLoading ? (
                  <Loading />
                ) : convError ? (
                  <ErrorBox text={convError} />
                ) : convs.length ? (
                  convs.map(c => (
                    <button
                      key={c.conversation_id}
                      className={activeId === c.conversation_id ? 'chosen' : ''}
                      onClick={() => {
                        void openConversation(c.conversation_id, c.awb)
                      }}
                    >
                      <b>{c.awb}</b>
                      <small>
                        {reasonName(c.reason_code)} · {langName(c.language)}
                      </small>
                      <em>{stateName(c.state)}</em>
                    </button>
                  ))
                ) : (
                  <Empty
                    title="No sessions"
                    text="Start a recovery from the NDR queue."
                  />
                )}
              </section>

              <section className="panel chat">
                <div className="chat-head" data-tour="chat-head">
                  <div>
                    <h2>{activeAwb || 'No active conversation'}</h2>
                    <p>
                      {active
                        ? `Workflow: ${stateName(active.state)} · Action: ${stateName(active.action)}`
                        : 'Start a recovery from the NDR Queue.'}
                    </p>
                  </div>
                </div>

                {notice && (
                  <div className="success">
                    <CheckCircle2 size={15} /> {notice}
                  </div>
                )}

                {!activeId ? (
                  <Empty
                    title="Select or start a recovery"
                    text="This panel simulates customer replies against the backend workflow engine."
                  />
                ) : (
                  <>
                    <div className="transcript" data-tour="transcript">
                      {messages.length ? (
                        messages.map((m, i) => (
                          <div key={i} className={`bubble ${m.role}`}>
                            <small>
                              {m.role === 'customer'
                                ? 'CUSTOMER'
                                : 'RECOVERY AGENT'}
                            </small>
                            {m.text}
                          </div>
                        ))
                      ) : (
                        <Empty
                          title="No messages yet"
                          text="Messages for this recovery session will appear here."
                        />
                      )}
                    </div>

                    {suggestions.length > 0 && (
                      <div className="suggestions" data-tour="suggestions">
                        <small>Suggested replies</small>
                        <label className="response-picker">
                          <span>Choose a quick response</span>
                          <select
                            aria-label="Choose a suggested customer response"
                            defaultValue=""
                            onChange={e => {
                              if (e.target.value) setReply(e.target.value)
                              e.target.value = ''
                            }}
                          >
                            <option value="" disabled>Select a response…</option>
                            {suggestions.map(s => (
                              <option key={s.value} value={s.value}>{s.label}</option>
                            ))}
                          </select>
                        </label>
                        <div className="suggestion-chips">
                          {suggestions.map(s => (
                            <button type="button" key={s.value} onClick={() => setReply(s.value)}>
                              {s.label}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}

                    <form
                      className="composer"
                      data-tour="composer"
                      onSubmit={e => {
                        e.preventDefault()
                        void send()
                      }}
                    >
                      <input
                        value={reply}
                        onChange={e => setReply(e.target.value)}
                        placeholder="Enter simulated customer response…"
                        disabled={sending}
                      />
                      <button
                        className="btn primary"
                        disabled={sending || !reply.trim()}
                      >
                        <Send size={14} /> Send reply
                      </button>
                    </form>

                    {active && (
                      <div className="facts" data-tour="session-facts">
                        <span>
                          Confirmed: <b>{active.customer_confirmed ? 'Yes' : 'No'}</b>
                        </span>
                        <span>
                          Opted out: <b>{active.customer_opted_out ? 'Yes' : 'No'}</b>
                        </span>
                        <span>
                          Reminders: <b>{active.reminder_count}</b>
                        </span>
                      </div>
                    )}
                  </>
                )}

                {actionError && <ErrorBox text={actionError} />}

                <div className="warning">
                  <ShieldCheck size={15} />
                  A simulated affirmative confirmation can trigger a sandbox TMS
                  write. Use only a designated test shipment.
                </div>
              </section>
            </div>
          )}

          {page === 'Shipments' && (
            <section className="panel lookup">
              <PanelTitle
                title="Shipment lookup"
                subtitle="Enter an AWB to retrieve privacy-safe shipment details"
              />

              <form data-tour="shipment-search" onSubmit={shipmentLookup}>
                <div className="search">
                  <Search size={16} />
                  <input
                    value={lookup}
                    onChange={e => setLookup(e.target.value)}
                    placeholder="Enter airway bill number (AWB)"
                  />
                </div>
                <button className="btn primary">
                  Find shipment <ArrowRight size={14} />
                </button>
              </form>

              <ShipmentView
                data={shipment}
                loading={shipLoading}
                error={shipError}
              />
            </section>
          )}

          {page === 'Analytics' && (
            <>
              <div className="kpis" data-tour="analytics-kpis">
                <Kpi
                  label="Loaded NDR records"
                  value={String(ndr.length)}
                  sub="Current page only"
                  icon={<Package />}
                />
                <Kpi
                  label="Sessions in memory"
                  value={String(convs.length)}
                  sub="Since backend startup"
                  icon={<MessageCircle />}
                />
                <Kpi
                  label="Resolved sessions"
                  value={String(convs.filter(c => c.state === 'RESOLVED').length)}
                  sub="Workflow marked resolved"
                  icon={<CheckCircle2 />}
                />
                <Kpi
                  label="Escalated sessions"
                  value={String(convs.filter(c => c.state === 'ESCALATED').length)}
                  sub="Needs review"
                  icon={<AlertCircle />}
                />
              </div>

              <div className="two-col">
                <section className="panel" data-tour="analytics-reasons">
                  <PanelTitle
                    title="NDR reason distribution"
                    subtitle="Current loaded page"
                  />
                  {reasonCounts.map(r => (
                    <Bar
                      key={r.code}
                      label={reasonName(r.code)}
                      count={r.count}
                      max={ndr.length}
                    />
                  ))}
                </section>

                <section className="panel">
                  <PanelTitle
                    title="Conversation states"
                    subtitle="In-memory sessions"
                  />
                  {states.length ? (
                    states.map(([s, n]) => (
                      <div className="state-row" key={s}>
                        {stateName(s)} <b>{n}</b>
                      </div>
                    ))
                  ) : (
                    <Empty
                      title="No conversation data"
                      text="Start a recovery session to populate this view."
                    />
                  )}
                </section>
              </div>

              <div className="notice warn" data-tour="analytics-limits">
                <AlertCircle size={16} />
                Historical trends, verified recovery rate, revenue saved and cost
                avoidance are unavailable from the current API. No illustrative
                values are displayed.
              </div>
            </>
          )}

          {page === 'Customers' && (
            <div className="two-col">
              <section className="panel" data-tour="customer-language">
                <PanelTitle
                  title="Language distribution"
                  subtitle={`Current NDR page · ${ndr.length} records`}
                />
                {Object.entries(
                  ndr.reduce<Record<string, number>>((a, c) => {
                    const k = c.preferred_language ?? 'unknown'
                    a[k] = (a[k] ?? 0) + 1
                    return a
                  }, {})
                )
                  .sort((a, b) => b[1] - a[1])
                  .map(([l, n]) => (
                    <Bar
                      key={l}
                      label={langName(l)}
                      count={n}
                      max={ndr.length}
                    />
                  ))}
              </section>

              <section className="panel" data-tour="customer-reasons">
                <PanelTitle
                  title="Delivery reasons"
                  subtitle="Current NDR page"
                />
                {reasonCounts.map(r => (
                  <div className="state-row" key={r.code}>
                    {reasonName(r.code)} <b>{r.count}</b>
                  </div>
                ))}
              </section>
            </div>
          )}

          {page === 'Settings & Help' && (
            <div className="two-col">
              <section className="panel" data-tour="replay-tour">
                <PanelTitle
                  title="Guided product tour"
                  subtitle="Learn the operations workspace"
                />
                <p className="muted">
                  Take an interactive tour of the workspace, NDR queue, recovery
                  simulation and shipment lookup.
                </p>
                <button className="btn primary" onClick={openTour}>
                  Start guided tour <ArrowRight size={14} />
                </button>
              </section>

              <section className="panel" data-tour="safety-boundaries">
                <PanelTitle
                  title="Safety and prototype boundaries"
                  subtitle="What this demo does and does not do"
                />
                <ul className="help-list">
                  <li>Explicit customer confirmation is required before a TMS action.</li>
                  <li>STOP prevents pending delivery actions from being executed.</li>
                  <li>Customer chat is simulated; no real messages are sent.</li>
                  <li>Conversation state is in memory and is lost on backend restart.</li>
                  <li>Historical analytics and verified recovery-rate reporting are not implemented.</li>
                  <li>Shipment views exclude customer contact and address details.</li>
                </ul>
              </section>
            </div>
          )}

          <footer>
            © 2026 Dellivery NDR Rescue
            <span>Sandbox operations prototype</span>
          </footer>
        </div>
      </main>

      {awb && page !== 'Shipments' && (
        <div className="overlay" onClick={() => setAwb('')}>
          <aside className="drawer" onClick={e => e.stopPropagation()}>
            <div className="drawer-head">
              <h2>Shipment details</h2>
              <button onClick={() => setAwb('')}>
                <X size={17} />
              </button>
            </div>

            <ShipmentView
              data={shipment}
              loading={shipLoading}
              error={shipError}
            />

            <button
              className="btn primary full"
              onClick={() => void start(awb)}
              disabled={!!starting}
            >
              {starting ? 'Starting…' : 'Start recovery'}
              <ArrowRight size={14} />
            </button>
          </aside>
        </div>
      )}

      {tourOpen && (
        <div className="tour-layer">
          <div className="tour-shade" />

          {tourRect && (
            <>
              <div
                className="tour-spotlight"
                style={{
                  top: Math.max(8, tourRect.top - 7),
                  left: Math.max(8, tourRect.left - 7),
                  width: Math.min(window.innerWidth - 16, tourRect.width + 14),
                  height: Math.min(window.innerHeight - 16, tourRect.height + 14)
                }}
              />

              <div
                className="tour-cursor"
                style={{
                  left: Math.min(
                    window.innerWidth - 34,
                    Math.max(8, tourRect.left + Math.min(tourRect.width * 0.72, 90))
                  ),
                  top: Math.min(
                    window.innerHeight - 38,
                    Math.max(8, tourRect.top + Math.min(tourRect.height * 0.7, 38))
                  )
                }}
              >
                ➤
              </div>
            </>
          )}

          <section
            className="tour-coach"
            style={
              tourRect
                ? {
                    left: Math.min(
                      Math.max(16, tourRect.left),
                      Math.max(16, window.innerWidth - 390)
                    ),
                    top:
                      tourRect.bottom + 266 > window.innerHeight
                        ? Math.max(16, tourRect.top - 260)
                        : Math.min(window.innerHeight - 250, tourRect.bottom + 16)
                  }
                : {
                    left: '50%',
                    top: '50%',
                    transform: 'translate(-50%, -50%)'
                  }
            }
          >
            <div className="tour-top">
              <b><Compass size={15} /> INTERACTIVE PRODUCT TOUR</b>
              <button aria-label="Close tour" onClick={closeTour}>
                <X size={17} />
              </button>
            </div>

            <div className="progress">
              {tour.map((_, i) => (
                <i key={i} className={i <= tourStep ? 'done' : ''} />
              ))}
            </div>

            <small>
              STEP {tourStep + 1} OF {tour.length} · {tour[tourStep].page.toUpperCase()}
            </small>

            <h2>{tour[tourStep].title}</h2>
            <p>{tour[tourStep].body}</p>

            <div className="tour-actions">
              <button className="link" onClick={closeTour}>Skip tour</button>

              <div>
                <button
                  disabled={!tourStep}
                  onClick={() => moveTour(tourStep - 1)}
                >
                  Back
                </button>

                <button
                  className="btn primary"
                  onClick={() =>
                    tourStep === tour.length - 1
                      ? closeTour()
                      : moveTour(tourStep + 1)
                  }
                >
                  {tourStep === tour.length - 1 ? 'Finish tour' : 'Next'}
                  <ArrowRight size={14} />
                </button>
              </div>
            </div>
          </section>
        </div>
      )}
    </div>
  )
}

function Kpi({
  label,
  value,
  sub,
  icon,
  tour
}: {
  label: string
  value: string
  sub: string
  icon: React.ReactNode
  tour?: string
}) {
  return (
    <div className="kpi" data-tour={tour}>
      <div>{icon}</div>
      <span>{label}</span>
      <b>{value}</b>
      <small>{sub}</small>
    </div>
  )
}

function PanelTitle({
  title,
  subtitle
}: {
  title: string
  subtitle: string
}) {
  return (
    <div className="panel-title">
      <div>
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </div>
    </div>
  )
}

function Bar({
  label,
  count,
  max
}: {
  label: string
  count: number
  max: number
}) {
  return (
    <div className="bar">
      <div>
        <span>{label}</span>
        <b>{count}</b>
      </div>
      <i>
        <em style={{ width: `${max ? (count / max) * 100 : 0}%` }} />
      </i>
    </div>
  )
}

function Loading() {
  return (
    <div className="empty">
      <RefreshCw size={18} /> Loading…
    </div>
  )
}

function ErrorBox({ text }: { text: string }) {
  return (
    <div className="error">
      <AlertCircle size={15} /> {text}
    </div>
  )
}

function Empty({ title, text }: { title: string; text: string }) {
  return (
    <div className="empty">
      <Package size={21} />
      <b>{title}</b>
      <span>{text}</span>
    </div>
  )
}

function NdrTable({
  rows,
  loading,
  error,
  onDetails,
  onStart,
  starting
}: {
  rows: NDR[]
  loading: boolean
  error: string
  onDetails: (s: string) => void
  onStart: (s: string) => void
  starting: string
}) {
  if (loading) return <Loading />
  if (error) return <ErrorBox text={error} />

  if (!rows.length) {
    return (
      <Empty
        title="No matching NDR events"
        text="Try changing your search or filters."
      />
    )
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>SHIPMENT / AWB</th>
            <th>DELIVERY REASON</th>
            <th>LANGUAGE</th>
            <th>PAYMENT</th>
            <th>ATTEMPTED</th>
            <th>ACTION</th>
          </tr>
        </thead>

        <tbody>
          {rows.map(r => (
            <tr key={r.ndr_id}>
              <td>
                <button className="awb" onClick={() => onDetails(r.awb)}>
                  {r.awb}
                </button>
                <small>{r.brand} · Attempt {r.attempt_no}</small>
              </td>
              <td>{reasonName(r.reason_code)}</td>
              <td>{langName(r.preferred_language)}</td>
              <td>{r.payment_mode}</td>
              <td>{dateText(r.attempted_at)}</td>
              <td>
                <button className="mini" onClick={() => onDetails(r.awb)}>
                  Details
                </button>{' '}
                <button
                  className="mini primary"
                  disabled={!!starting}
                  onClick={() => onStart(r.awb)}
                >
                  {starting === r.awb ? 'Starting…' : 'Recover'}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ShipmentView({
  data,
  loading,
  error
}: {
  data: Shipment | null
  loading: boolean
  error: string
}) {
  if (loading) return <Loading />
  if (error) return <ErrorBox text={error} />

  if (!data) {
    return (
      <Empty
        title="No shipment selected"
        text="Enter an AWB or choose a shipment from the NDR queue."
      />
    )
  }

  const next = data.next_attempt
    ? typeof data.next_attempt === 'string'
      ? data.next_attempt
      : [data.next_attempt.date, data.next_attempt.slot]
          .filter(Boolean)
          .join(' · ')
    : 'Not scheduled'

  return (
    <div className="shipment-view">
      <div className="shipment-hero">
        <small>SHIPMENT STATUS</small>
        <b>{stateName(data.status)}</b>
        <span>{data.brand} · {data.awb}</span>
      </div>

      <div className="shipment-facts">
        <div>
          Payment mode
          <b>{data.payment_mode}</b>
        </div>
        <div>
          COD amount
          <b>₹{data.cod_amount.toLocaleString('en-IN')}</b>
        </div>
        <div>
          Next attempt
          <b>{next || 'Not scheduled'}</b>
        </div>
        <div>
          Customer opted out
          <b>{data.opted_out ? 'Yes' : 'No'}</b>
        </div>
      </div>

      <h3>Delivery timeline</h3>

      {data.timeline.length ? (
        data.timeline.map((t, i) => (
          <div className="timeline" key={i}>
            <b>{stateName(t.event)}</b>
            <small>{dateText(t.at)}</small>
          </div>
        ))
      ) : (
        <p className="muted">No timeline events available.</p>
      )}

      <p className="muted">
        <ShieldCheck size={13} /> Customer contact and address details are excluded.
      </p>
    </div>
  )
}
