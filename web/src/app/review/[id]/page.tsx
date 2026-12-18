import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { ReviewView } from "./review-view";

async function Review({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ReviewView id={id} />;
}

export default function ReviewPage(props: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={<Skeleton className="h-[70vh]" />}>
      <Review {...props} />
    </Suspense>
  );
}
