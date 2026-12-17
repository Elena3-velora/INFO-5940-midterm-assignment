import type { DocLine } from '../api/types'
import styles from './ExportPreview.module.css'
import { NO_LETTER_PREVIEW } from './exportText'

interface Props {
  resume: DocLine[]
  coverLetter: DocLine[] | null
}

/**
 * A plain preview of the lines the files will print (decision 8, D-9). The server
 * lays them out once; this shows content and order, not a print layout.
 */
export function ExportPreview({ resume, coverLetter }: Props) {
  return (
    <div className={styles.preview}>
      <section className={styles.panel} aria-labelledby="preview-resume">
        <h3 id="preview-resume" className={styles.panelTitle}>
          Resume
        </h3>
        <Lines lines={resume} />
      </section>
      <section className={styles.panel} aria-labelledby="preview-letter">
        <h3 id="preview-letter" className={styles.panelTitle}>
          Cover letter
        </h3>
        {coverLetter ? <Lines lines={coverLetter} /> : <p className={styles.empty}>{NO_LETTER_PREVIEW}</p>}
      </section>
    </div>
  )
}

function Lines({ lines }: { lines: DocLine[] }) {
  return (
    <div className={styles.document} data-testid="preview-lines">
      {lines.map((line, index) => (
        <PreviewLine key={index} line={line} />
      ))}
    </div>
  )
}

function PreviewLine({ line }: { line: DocLine }) {
  switch (line.kind) {
    case 'name':
      return <p className={styles.name} data-kind="name">{line.text}</p>
    case 'section':
      return <h4 className={styles.section} data-kind="section">{line.text}</h4>
    case 'entry':
      return <p className={styles.entry} data-kind="entry">{line.text}</p>
    case 'bullet':
      return <p className={styles.bullet} data-kind="bullet">• {line.text}</p>
    case 'paragraph':
      return <p className={styles.paragraph} data-kind="paragraph">{line.text}</p>
    default:
      return <p className={styles.line} data-kind={line.kind}>{line.text}</p>
  }
}
