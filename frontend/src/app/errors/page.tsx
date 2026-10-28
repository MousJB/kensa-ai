import { Suspense } from "react";
import { Loading } from "@/components/ui";
import { ErrorsView } from "@/views/errors";

export default function Page() {
  return (
    <Suspense fallback={<Loading />}>
      <ErrorsView />
    </Suspense>
  );
}
