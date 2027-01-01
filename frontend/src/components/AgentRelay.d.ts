import type { ReactNode } from "react";

export interface RelayAgent {
  id: string;
  name: string;
  task?: string;
  icon?: ReactNode;
  color?: string;
  disabled?: boolean;
}

export interface AgentRelayProps {
  agents?: RelayAgent[];
  value?: string;
  defaultValue?: string;
  onChange?: (id: string) => void;
  label?: string;
  width?: number;
  spacing?: number;
  duration?: number;
  showTasks?: boolean;
  colored?: boolean;
  disabled?: boolean;
  className?: string;
}

export default function AgentRelay(props: AgentRelayProps): React.ReactElement;
