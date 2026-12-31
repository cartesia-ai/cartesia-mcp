import type { App } from "@modelcontextprotocol/ext-apps";

/** The parts of an MCP tool result the cards read. */
export type ToolResult = {
  isError?: boolean;
  content?: { type: string; text?: string }[];
  structuredContent?: unknown;
  _meta?: Record<string, unknown>;
};

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function resultText(result: ToolResult) {
  return result.content?.find((block) => block.type === "text")?.text;
}

/** A tool's data. Some hosts pass on only the text, which holds the same data as JSON. */
export function readData(result: ToolResult): Record<string, unknown> | undefined {
  let data = result.structuredContent;
  if (!isRecord(data)) {
    try {
      data = JSON.parse(resultText(result) ?? "");
    } catch {
      return undefined;
    }
  }
  if (!isRecord(data)) return undefined;
  return isRecord(data.result) ? data.result : data;
}

export function errorText(result: ToolResult, fallback: string) {
  return resultText(result)?.trim().slice(0, 240) || fallback;
}

/** Calls a tool on our server, and throws an error the user can read if it fails. */
export async function callTool(app: App, name: string, args: Record<string, unknown>) {
  const result = (await app.callServerTool({ name, arguments: args })) as ToolResult;
  if (result.isError) throw new Error(errorText(result, `${name} failed`));
  return readData(result);
}
