import { memo, useState } from 'react'
import ReactMarkdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'

function CodeBlock({ children, ...props }: React.HTMLAttributes<HTMLElement>) {
  const text = String(children).replace(/\n$/, '')
  const [copied, setCopied] = useState(false)

  const copy = () => {
    navigator.clipboard?.writeText(text).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    })
  }

  return (
    <div className="code-block">
      <button type="button" className="code-copy" onClick={copy} aria-label="Copy code">
        {copied ? '✓' : '⧉'}
      </button>
      <pre>
        <code {...props}>{children}</code>
      </pre>
    </div>
  )
}

const components: Components = {
  code({ children, className, ...props }) {
    const isBlock = className?.includes('language-')
    if (isBlock) {
      return <CodeBlock {...props} className={className}>{children}</CodeBlock>
    }
    return (
      <code className={className} {...props}>
        {children}
      </code>
    )
  },
}

function Markdown({ content }: { content: string }) {
  return (
    <div className="markdown">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {content}
      </ReactMarkdown>
    </div>
  )
}

export default memo(Markdown)
