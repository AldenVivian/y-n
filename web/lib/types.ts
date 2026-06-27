export type Sender = "user" | "character" | "narrator";

export interface Character {
  id: string;
  name: string;
  persona: string;
  avatar_seed?: string | null;
}

export interface StateSnapshot {
  affinity: Record<string, number>;
  flags: Record<string, string[]>;
  plot: { act?: number; location?: string };
  facts: string[];
  open_threads: string[];
}

export interface Message {
  id: string;
  parent_id: string | null;
  sender: Sender;
  character_id: string | null;
  content: string;
  is_proactive: boolean;
  state_snapshot: Partial<StateSnapshot>;
  created_at: string;
}

export interface Story {
  id: string;
  title: string;
  premise: string;
  current_node_id: string | null;
  created_at: string;
  proactive_enabled: boolean;
  is_mature: boolean;
  model: string;
  open_threads: string[];
}

export interface StorySummary {
  id: string;
  title: string;
  created_at: string;
  current_node_id: string | null;
}

export interface Thread {
  story: Story;
  characters: Character[];
  messages: Message[];
}
