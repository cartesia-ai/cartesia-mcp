import { Copy } from "lucide-react";
import type { ReactNode } from "react";

import { ActionButton } from "../shared/button.tsx";
import { copyText } from "../shared/clipboard.ts";
import { localeFlag, localeLabel, titleCase, type Voice, voiceAccents } from "./voice.ts";

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="min-w-0 wrap-anywhere">{children}</dd>
    </>
  );
}

function Languages({ voice }: { voice: Voice }) {
  const locales = voiceAccents(voice).map(({ locale }) => locale);
  const names = locales.map((locale) => (
    <li key={locale}>
      <span aria-hidden="true">{localeFlag(locale)}</span> {localeLabel(locale)}
    </li>
  ));
  if (locales.length === 1) return <ul>{names}</ul>;
  return (
    <details>
      <summary className="w-fit underline decoration-dotted underline-offset-4">
        {locales.length} languages
      </summary>
      <ul className="mt-1 flex flex-col gap-1">{names}</ul>
    </details>
  );
}

export function Details({ voice, voiceId }: { voice: Voice; voiceId: string }) {
  const age = voice.age ?? voice.age_group;
  const useCases = voice.use_cases ?? [];
  return (
    <dl className="grid grid-cols-[92px_minmax(0,1fr)] gap-x-4 gap-y-3 border-t border-boundary p-4">
      <Row label="Voice ID">
        <div className="-my-1.5 flex items-center gap-1">
          <code title={voiceId} className="truncate text-[13px]">
            {voiceId}
          </code>
          <ActionButton icon={Copy} label="Copy voice ID" action={() => copyText(voiceId)} />
        </div>
      </Row>
      {voice.description && <Row label="Description">{voice.description}</Row>}
      {voiceAccents(voice).length > 0 && (
        <Row label="Languages">
          <Languages voice={voice} />
        </Row>
      )}
      {age && <Row label="Age">{titleCase(String(age))}</Row>}
      {useCases.length > 0 && (
        <Row label="Use cases">
          <ul className="flex flex-wrap gap-1.5">
            {useCases.map((useCase) => (
              <li key={useCase} className="rounded-full bg-field px-2.5 text-[13px]">
                {titleCase(useCase)}
              </li>
            ))}
          </ul>
        </Row>
      )}
    </dl>
  );
}
