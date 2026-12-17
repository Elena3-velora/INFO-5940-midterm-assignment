import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api, fallbackFilename, filenameFrom, messageFor, UNIFORM_ERROR } from './client'
import { makeSession } from '../test/session'

/**
 * Unit 6 Step 8: the export call. Asserts what the server receives and what the
 * screen will show, including the server's own refusal messages.
 */

interface Call {
  url: string
  init: RequestInit
}

let calls: Call[] = []

function serve(response: Response): void {
  calls = []
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init: RequestInit) => {
      calls.push({ url, init })
      return Promise.resolve(response)
    }),
  )
}

const envelope = (status: number, code: string, message: string): Response =>
  new Response(JSON.stringify({ error: { code, message } }), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })

/**
 * The bytes of a Blob, whichever implementation made it. The stubbed fetch returns
 * Node's own Response, so `response.blob()` gives Node's Blob, which jsdom's
 * FileReader rejects on Node 20 and 22. jsdom's Blob, by contrast, has no
 * arrayBuffer(). Use arrayBuffer() when the Blob has it, FileReader otherwise.
 */
const bytesOf = async (blob: Blob): Promise<number[]> => {
  if (typeof blob.arrayBuffer === 'function') {
    return [...new Uint8Array(await blob.arrayBuffer())]
  }
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve([...new Uint8Array(reader.result as ArrayBuffer)])
    reader.onerror = () => reject(reader.error)
    reader.readAsArrayBuffer(blob)
  })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('exportFiles', () => {
  it('posts the contents and format and returns the named file', async () => {
    serve(
      new Response(new Uint8Array([37, 80, 68, 70]), {
        status: 200,
        headers: {
          'Content-Type': 'application/pdf',
          'Content-Disposition': 'attachment; filename="Priya_Natarajan_Resume.pdf"',
        },
      }),
    )
    const file = await api.exportFiles('s1', 'resume', 'pdf')
    expect(calls).toHaveLength(1)
    expect(calls[0].url).toBe('/api/sessions/s1/export')
    expect(calls[0].init.method).toBe('POST')
    expect(JSON.parse(String(calls[0].init.body))).toEqual({ contents: 'resume', format: 'pdf' })
    expect(file.filename).toBe('Priya_Natarajan_Resume.pdf')
    expect(await bytesOf(file.blob)).toEqual([37, 80, 68, 70])
  })

  it('falls back to a name by contents when the header is missing', async () => {
    serve(new Response('zip', { status: 200 }))
    expect((await api.exportFiles('s1', 'both', 'docx')).filename).toBe('Application.zip')
  })

  it('turns a 409 EXPORT_BLOCKED into an error showing the server reasons', async () => {
    serve(envelope(409, 'EXPORT_BLOCKED', 'Your name is required before export.'))
    const error = await api.exportFiles('s1', 'resume', 'docx').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).code).toBe('EXPORT_BLOCKED')
    expect(messageFor(error)).toBe('Your name is required before export.')
  })

  it('shows the 422 character message as the server wrote it', async () => {
    const text =
      'The PDF font cannot show "李" (U+674E) in "李明". Please export as DOCX instead.'
    serve(envelope(422, 'INVALID_INPUT', text))
    expect(messageFor(await api.exportFiles('s1', 'resume', 'pdf').catch((e: unknown) => e))).toBe(
      text,
    )
  })

  it('still uses the uniform message for an unknown code', async () => {
    serve(envelope(500, 'INTERNAL_ERROR', 'Traceback ...'))
    expect(messageFor(await api.exportFiles('s1', 'resume', 'pdf').catch((e: unknown) => e))).toBe(
      UNIFORM_ERROR,
    )
  })
})

describe('file name helpers', () => {
  it('reads the quoted name', () => {
    expect(filenameFrom('attachment; filename="Resume.docx"')).toBe('Resume.docx')
    expect(filenameFrom(null)).toBeNull()
    expect(filenameFrom('attachment')).toBeNull()
  })

  it('falls back by contents and format', () => {
    expect(fallbackFilename('resume', 'pdf')).toBe('Resume.pdf')
    expect(fallbackFilename('cover_letter', 'docx')).toBe('Cover_Letter.docx')
    expect(fallbackFilename('both', 'pdf')).toBe('Application.zip')
  })
})

describe('JSON calls still go through the same path', () => {
  it('getSession parses the session', async () => {
    serve(
      new Response(JSON.stringify(makeSession({ session_id: 'x' })), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    expect((await api.getSession('x')).session_id).toBe('x')
  })
})
