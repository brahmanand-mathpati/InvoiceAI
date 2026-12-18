import raw from "./sample-invoices.json";
import { ExtractionSchema, type Extraction } from "./schema";

export interface Sample {
  id: string;
  file: string;
  type: string;
  label: string;
  note: string;
  data: Extraction;
}

/** The 4 bundled sample files in public/samples, with the answer a careful reader would give. */
export const SAMPLES: Sample[] = raw.map((s) => ({ ...s, data: ExtractionSchema.parse(s.data) }));

export function findSample(id: string): Sample | undefined {
  return SAMPLES.find((s) => s.id === id);
}

export const samplePath = (s: Sample) => `/samples/${s.file}`;
export const sampleThumb = (s: Sample) => `/samples/${s.id}-thumb.png`;
