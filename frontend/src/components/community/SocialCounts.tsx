"use client";

import { useT } from "@/i18n/client";
import type { PinSummary } from "@/lib/api/types";

export function Heart({ filled = false }: { filled?: boolean }) {
  return (
    <svg viewBox="0 0 24 24" width="16" height="16" fill={filled ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 20.5s-7.5-4.6-9-10a4.8 4.8 0 0 1 9-3 4.8 4.8 0 0 1 9 3c-1.5 5.4-9 10-9 10z" />
    </svg>
  );
}

function Bubble() {
  return (
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true">
      <path d="M4 5h16v11H9l-5 4z" />
    </svg>
  );
}

/** Under a card in a list: how many, not a button (the whole card is a link).
 * Both counts show, 0 included, likes first (a tester, 2026-11-27). The heart
 * is filled only on a catch you liked, as on the like button. */
export function SocialCounts({ pin }: { pin: PinSummary }) {
  const t = useT().social;
  const likes = pin.like_count ?? 0;
  const comments = pin.comment_count ?? 0;
  const liked = pin.liked_by_me ?? false;
  return (
    <span className="pin-card-social">
      <span className={liked ? "is-liked" : undefined}>
        <span aria-hidden="true">
          <Heart filled={liked} /> {likes}
        </span>
        <span className="sr-only">{t.likes(likes)}</span>
      </span>
      <span>
        <span aria-hidden="true">
          <Bubble /> {comments}
        </span>
        <span className="sr-only">{t.commentCount(comments)}</span>
      </span>
    </span>
  );
}
