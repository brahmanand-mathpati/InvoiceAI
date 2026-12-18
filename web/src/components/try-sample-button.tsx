"use client";

import { Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { STEP_LABEL, processFile, sampleFile, type Step } from "@/lib/process";
import { SAMPLES, samplePath } from "@/lib/samples";

/** Runs the maths-error sample through the real pipeline and opens it in Review. */
export function TrySampleButton({ sampleId = "copperleaf", ...props }: { sampleId?: string } & React.ComponentProps<typeof Button>) {
  const router = useRouter();
  const [step, setStep] = useState<Step | null>(null);
  const sample = SAMPLES.find((s) => s.id === sampleId) ?? SAMPLES[0];

  async function run() {
    setStep("uploading");
    try {
      const file = await sampleFile(samplePath(sample), sample.file, sample.type);
      const rec = await processFile(file, { sampleId: sample.id, samplePath: samplePath(sample), onStep: setStep });
      router.push(`/review/${rec.id}`);
    } catch (e) {
      toast.error((e as Error).message);
      setStep(null);
    }
  }

  return (
    <Button onClick={run} disabled={step !== null} {...props}>
      {step ? (
        <>
          <Loader2 className="animate-spin" aria-hidden />
          {STEP_LABEL[step]}…
        </>
      ) : (
        "Try a sample"
      )}
    </Button>
  );
}
