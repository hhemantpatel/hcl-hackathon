// Shared types: each feature adds its types here.
// They describe the JSON shapes the backend sends, so TypeScript can catch typos.

export interface Health {
  status: string;
}
