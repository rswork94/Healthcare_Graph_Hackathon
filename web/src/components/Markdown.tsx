/** Markdown for RCA and report bodies (GitHub-flavoured: tables, task lists). Raw HTML is not rendered. */
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { cx } from "./ui";

export function Markdown({ children, className }: { children: string; className?: string }) {
  return (
    <div className={cx("prose-hc text-text", className)}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ href, children: content }) => (
            <a href={href} target="_blank" rel="noreferrer noopener">
              {content}
            </a>
          ),
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
