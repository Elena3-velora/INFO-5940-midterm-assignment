import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ErrorBanner } from './ErrorBanner'
import { PrivacyNotice } from './PrivacyNotice'
import { ProgressIndicator } from './ProgressIndicator'
import { SessionEndedScreen } from './SessionEndedScreen'
import { StaleBanner } from './StaleBanner'
import { StepFrame } from './StepFrame'

const noStale = { matches: false, suggestions: false, cover_letter: false }

describe('ProgressIndicator', () => {
  // FR-902: nine steps.
  it('shows nine steps and names the current one', () => {
    render(<ProgressIndicator current={3} />)
    expect(screen.getByText(/Step 3 of 9/)).toBeInTheDocument()
    expect(screen.getAllByRole('listitem')).toHaveLength(9)
  })

  it('marks the current step for assistive technology', () => {
    render(<ProgressIndicator current={5} />)
    const current = screen.getAllByRole('listitem').find((li) => li.getAttribute('aria-current'))
    expect(current).toHaveAttribute('aria-current', 'step')
  })
})

describe('StaleBanner', () => {
  // P-FE-2: one banner per stale flag.
  it('renders nothing when nothing is stale', () => {
    const { container } = render(<StaleBanner stale={noStale} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('renders one banner per stale flag', () => {
    render(<StaleBanner stale={{ matches: true, suggestions: true, cover_letter: false }} />)
    expect(screen.getAllByRole('alert')).toHaveLength(2)
  })

  // NFR-803
  it('uses role=alert so a screen reader announces it', () => {
    render(<StaleBanner stale={{ ...noStale, cover_letter: true }} />)
    expect(screen.getByRole('alert')).toHaveTextContent(/cover letter is out of date/i)
  })
})

describe('ErrorBanner', () => {
  // NFR-803
  it('uses role=alert', () => {
    render(<ErrorBanner message="Something failed" onRetry={vi.fn()} onDismiss={vi.fn()} />)
    expect(screen.getByRole('alert')).toHaveTextContent('Something failed')
  })

  it('renders the message it is given, whichever code produced it', () => {
    const busy = 'Your last request is still running. Please wait a moment and try again.'
    render(<ErrorBanner message={busy} onRetry={vi.fn()} onDismiss={vi.fn()} />)
    expect(screen.getByRole('alert')).toHaveTextContent(busy)
  })

  // NFR-801: keyboard reachable.
  it('exposes retry and dismiss as real buttons', async () => {
    const onRetry = vi.fn()
    const onDismiss = vi.fn()
    render(<ErrorBanner message="x" onRetry={onRetry} onDismiss={onDismiss} />)
    await userEvent.tab()
    await userEvent.keyboard('{Enter}')
    expect(onRetry).toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: /dismiss/i }))
    expect(onDismiss).toHaveBeenCalled()
  })

  it('hides Retry when there is nothing to retry', () => {
    render(<ErrorBanner message="x" onDismiss={vi.fn()} />)
    expect(screen.queryByRole('button', { name: /retry/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /dismiss/i })).toBeInTheDocument()
  })
})

describe('StepFrame', () => {
  const props = {
    title: 'Step 1',
    busy: false,
    canGoBack: false,
    canGoNext: true,
    onBack: vi.fn(),
    onNext: vi.fn(),
  }

  // P-FE-5: while busy, both navigation controls are disabled.
  it('disables both controls while busy', () => {
    render(
      <StepFrame {...props} busy canGoBack>
        <p>body</p>
      </StepFrame>,
    )
    expect(screen.getByRole('button', { name: /back/i })).toBeDisabled()
    expect(screen.getByRole('button', { name: /working/i })).toBeDisabled()
  })

  it('disables Back on the first step', () => {
    render(
      <StepFrame {...props}>
        <p>body</p>
      </StepFrame>,
    )
    expect(screen.getByRole('button', { name: /back/i })).toBeDisabled()
  })

  it('marks the section aria-busy while working', () => {
    const { container } = render(
      <StepFrame {...props} busy>
        <p>body</p>
      </StepFrame>,
    )
    expect(container.querySelector('[aria-busy="true"]')).not.toBeNull()
  })

  // NFR-801
  it('reaches both controls by keyboard in order', async () => {
    const onNext = vi.fn()
    render(
      <StepFrame {...props} canGoBack onNext={onNext}>
        <p>body</p>
      </StepFrame>,
    )
    await userEvent.tab()
    await userEvent.tab()
    await userEvent.keyboard('{Enter}')
    expect(onNext).toHaveBeenCalled()
  })
})

describe('PrivacyNotice', () => {
  // US-FOUNDATION-03
  it('states that nothing is saved', () => {
    render(<PrivacyNotice onAcknowledge={vi.fn()} />)
    expect(screen.getByText(/Nothing is saved/i)).toBeInTheDocument()
    expect(screen.getByText(/two hours of inactivity/i)).toBeInTheDocument()
  })

  it('acknowledges on click', async () => {
    const onAcknowledge = vi.fn()
    render(<PrivacyNotice onAcknowledge={onAcknowledge} />)
    await userEvent.click(screen.getByRole('button', { name: /understand/i }))
    expect(onAcknowledge).toHaveBeenCalled()
  })
})

describe('SessionEndedScreen', () => {
  // P-FE-4
  it('explains that nothing was saved', () => {
    render(<SessionEndedScreen onStartOver={vi.fn()} />)
    expect(screen.getByRole('heading', { name: /session has ended/i })).toBeInTheDocument()
    expect(screen.getByText(/never stored/i)).toBeInTheDocument()
  })

  it('offers a way to start over', async () => {
    const onStartOver = vi.fn()
    render(<SessionEndedScreen onStartOver={onStartOver} />)
    await userEvent.click(screen.getByRole('button', { name: /start over/i }))
    expect(onStartOver).toHaveBeenCalled()
  })
})
