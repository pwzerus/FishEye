"use client";

import { Fragment, useEffect, useRef, useState } from "react";

import Link from "@/components/LocaleLink";
import { useLocale, useT } from "@/i18n/client";
import { localePath } from "@/i18n/config";
import { ApiError } from "@/lib/api/client";
import {
  getTripPlanAllowance,
  postTripPlan,
  type TripOption,
  type TripPlanAllowance,
  type TripPlanResponse,
} from "@/lib/api/session";

export interface TripFish {
  common_name: string;
  label: string;
}

const OPTIONS: TripOption[] = ["first_time", "shore_only"];
const MAX_DAYS_AHEAD = 30; // backend api/trip_plan.py

function isoDay(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

type Facts = Record<string, { source: string; url: string | null }>;

/** A plan line: **bold** and [F#] source tags (adjacent tags in one superscript). */
function Rich({ text, facts }: { text: string; facts: Facts }) {
  const parts = text.split(/((?:\s*\[F\d+\])+|\*\*[^*]+\*\*)/g).filter(Boolean);
  return (
    <>
      {parts.map((part, i) => {
        if (part.startsWith("**")) return <strong key={i}>{part.slice(2, -2)}</strong>;
        const ids = part.match(/F\d+/g);
        if (ids && /^\s*\[F/.test(part)) {
          return (
            <sup key={i} className="trip-src">
              {ids.map((id, k) => {
                const f = facts[id];
                const n = id.slice(1);
                return (
                  <Fragment key={id}>
                    {k > 0 && ", "}
                    {f?.url ? (
                      <a href={f.url} target="_blank" rel="noopener noreferrer" title={f.source}>
                        {n}
                      </a>
                    ) : (
                      <span title={f?.source}>{n}</span>
                    )}
                  </Fragment>
                );
              })}
            </sup>
          );
        }
        return <Fragment key={i}>{part}</Fragment>;
      })}
    </>
  );
}

export function TripPlanner({ fish, pagePath }: { fish: TripFish[]; pagePath: string }) {
  const t = useT().tripPlan;
  const common = useT().common;
  const locale = useLocale();
  const today = new Date();
  const last = new Date(today.getTime() + MAX_DAYS_AHEAD * 86_400_000);

  const [place, setPlace] = useState("");
  const [day, setDay] = useState(isoDay(today));
  const [target, setTarget] = useState("");
  const [options, setOptions] = useState<Set<TripOption>>(new Set());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [plan, setPlan] = useState<TripPlanResponse | null>(null);
  const [allowance, setAllowance] = useState<TripPlanAllowance | null>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const planRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getTripPlanAllowance()
      .then(setAllowance)
      .catch(() => setAllowance(null));
  }, []);

  const signedOut = allowance !== null && !allowance.signed_in;
  const usedUp = allowance?.signed_in === true && allowance.remaining === 0;
  const labels: Record<TripOption, string> = { first_time: t.firstTime, shore_only: t.noBoat };

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (busy || !place.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const res = await postTripPlan({ place: place.trim(), day, fish: target || null, options: [...options], lang: locale });
      setPlan(res);
      setAllowance(res.allowance);
      requestAnimationFrame(() => planRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
    } catch (err) {
      if (err instanceof ApiError && err.status === 429 && allowance?.signed_in) {
        setAllowance({ ...allowance, remaining: 0 });
      }
      setError(err instanceof ApiError ? err.message : common.requestFailed);
    } finally {
      setBusy(false);
    }
  }

  function again() {
    setPlan(null);
    setError(null);
    formRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  const facts: Facts = Object.fromEntries((plan?.facts ?? []).map((f) => [f.id, f]));
  const loginHref = `/login?next=${encodeURIComponent(localePath(locale, pagePath))}`;

  return (
    <div className="trip-planner">
      <form ref={formRef} className="trip-form" onSubmit={submit}>
        <label className="field">
          <span>{t.place}</span>
          <input
            value={place}
            onChange={(e) => setPlace(e.target.value)}
            placeholder={t.placeHint}
            maxLength={80}
            autoComplete="postal-code"
            required
          />
        </label>
        <div className="trip-row">
          <label className="field">
            <span>{t.day}</span>
            <input type="date" value={day} min={isoDay(today)} max={isoDay(last)} onChange={(e) => setDay(e.target.value)} required />
          </label>
          <label className="field">
            <span>{t.fish}</span>
            <select value={target} onChange={(e) => setTarget(e.target.value)}>
              <option value="">{t.anyFish}</option>
              {fish.map((f) => (
                <option key={f.common_name} value={f.common_name}>
                  {f.label}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="trip-options">
          {OPTIONS.map((o) => (
            <label key={o} className={`trip-chip${options.has(o) ? " on" : ""}`}>
              <input
                type="checkbox"
                checked={options.has(o)}
                onChange={(e) => {
                  const next = new Set(options);
                  if (e.target.checked) next.add(o);
                  else next.delete(o);
                  setOptions(next);
                }}
              />
              {labels[o]}
            </label>
          ))}
        </div>
        {signedOut ? (
          <Link href={loginHref} className="btn btn-primary trip-submit">
            {common.signIn}
          </Link>
        ) : (
          <button type="submit" className="btn btn-primary trip-submit" disabled={busy || usedUp || !place.trim()}>
            {busy ? t.working : t.submit}
          </button>
        )}
        {usedUp ? (
          <p className="trip-left">{t.usedUp}</p>
        ) : (
          allowance?.signed_in && !allowance.plus && allowance.remaining !== null && (
            <p className="trip-left">{t.left(allowance.remaining)}</p>
          )
        )}
        {error && !usedUp && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
      </form>

      {plan && (
        <div ref={planRef} className="trip-plan reveal" aria-live="polite">
          {plan.refusal ? (
            <>
              <p className="trip-refusal">
                {plan.refusal === "place_not_found"
                  ? t.placeNotFound
                  : plan.refusal === "state_not_open"
                    ? t.stateNotOpen
                    : t.noWater(plan.place_label ?? place)}
              </p>
              {plan.refusal === "no_water" && plan.nearby && plan.nearby.length > 0 && (
                <section className="trip-section trip-nearby">
                  <h2>{t.nearbyTitle}</h2>
                  <p className="trip-nearby-note">{t.nearbyNote}</p>
                  <ul>
                    {plan.nearby.map((n) => (
                      <li key={n.name + n.km}>
                        <strong>{n.name}</strong> · {t.nearbyKm(n.km)} ·{" "}
                        {n.basis === "agency"
                          ? t.nearbyAgency((locale.startsWith("zh") ? n.agency_zh : n.agency) ?? "")
                          : t.nearbyOpen}
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </>
          ) : (
            <>
              {plan.why && (
                <section className="trip-why">
                  <h2>{t.whyTitle}</h2>
                  <p>
                    <Rich text={plan.why} facts={facts} />
                  </p>
                </section>
              )}
              {plan.sections.map((s) => (
                <section key={s.key} className={`trip-section trip-${s.key}`}>
                  <h2>{t.headings[s.key]}</h2>
                  {s.key === "missing" ? (
                    <ul>
                      {s.items.map((m, i) => (
                        <li key={i}>{m}</li>
                      ))}
                    </ul>
                  ) : (
                    s.items.map((line, i) => (
                      <p key={i}>
                        <Rich text={line} facts={facts} />
                      </p>
                    ))
                  )}
                </section>
              ))}
              <p className="trip-note">{t.sourcesNote}</p>
            </>
          )}
          <button type="button" className="btn btn-secondary trip-again" onClick={again}>
            {t.again}
          </button>
        </div>
      )}
    </div>
  );
}
