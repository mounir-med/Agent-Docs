import { useEffect, useId, useState } from "react";
import ReactMarkdown, { type Components } from "react-markdown";

function Diagram({ source }: { source: string }) {
  const id = useId().replace(/:/g, "");
  const [svg, setSvg] = useState("");
  useEffect(() => {
    let active = true;
    import("mermaid")
      .then(({ default: mermaid }) => {
        mermaid.initialize({ startOnLoad: false, securityLevel: "strict" });
        return mermaid.render(`diagram-${id}`, source);
      })
      .then((result) => {
        if (active) setSvg(result.svg);
      })
      .catch(() => {
        if (active) setSvg("");
      });
    return () => {
      active = false;
    };
  }, [id, source]);
  return svg ? (
    <div
      className="diagram"
      role="img"
      aria-label="Diagramme Mermaid"
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  ) : (
    <pre>
      <code>{source}</code>
    </pre>
  );
}

const components: Components = {
  code({ className, children, ...props }) {
    const source = String(children).replace(/\n$/, "");
    if (className?.includes("language-mermaid"))
      return <Diagram source={source} />;
    return (
      <code className={className} {...props}>
        {children}
      </code>
    );
  },
};

export default function MarkdownViewer({ content }: { content: string }) {
  return <ReactMarkdown components={components}>{content}</ReactMarkdown>;
}
