type Value = string | number | boolean | null;
type Props = Record<string, Value>;
type Field = {
  type: "string" | "integer" | "boolean";
  title?: string;
  enum?: Value[];
  default?: Value;
};
type Catalog = Record<string, {
  title: string;
  description: string;
  example: Props;
  shortcut: boolean;
  inputSchema: { properties: Record<string, Field> };
}>;
type Draft = { operation: string; props: Props };
type Submission = Draft & { command_id?: string };
type Diagnostic = {
  code: string;
  message: string;
  file?: string;
  line?: number;
  exception?: string;
  function?: string;
  hint?: string;
  example?: Props;
};
type Step = {
  cli: string;
  action: string;
  request?: unknown;
  mcp_tool?: string;
  mcp?: string;
};
type NextAction = { label: string; cli: string; mcp_tool: string; request: unknown };
type Result = {
  operation?: string;
  command_id?: string;
  source?: string;
  output?: unknown;
  error?: Diagnostic;
  draft?: Draft;
  summary?: {agent_guidance: {next_actions: NextAction[]}};
};
type Receipt = Result & { operation: string; command_id: string; source: string };
type WorkbenchState = { session: string; history: Receipt[]; draft: Draft | null };
type Published = { publisher: string; topic: string; seq: number; payload: unknown };
type OperationAction = "run" | "save" | "validate";
type Replies = {
  bootstrap: { catalog: Catalog; name: string; unit: {title: string; subscribe: Record<string, string[]>} };
  state: WorkbenchState;
  inbox: { events: Published[] };
  debug: { notes: string[] };
  guide: { steps: Step[]; unknown_outcome: string };
  save: Result;
  run: Result;
  validate: Result & Partial<Draft>;
};
