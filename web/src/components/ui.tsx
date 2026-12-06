/** The console's small UI kit: buttons, cards, badges, tabs, drawers and empty/error states. */
import {
  forwardRef,
  useEffect,
  useId,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type HTMLAttributes,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
  type SelectHTMLAttributes,
  type InputHTMLAttributes,
} from "react";
import { createPortal } from "react-dom";
import { describeError, isApiError } from "../api/client";
import { api } from "../api/endpoints";
import type { Tone } from "../lib/colors";
import { useSession } from "../state/session";
import { toast } from "../state/store";
import { Icon, type IconName } from "./Icon";

export function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}

// --- buttons -------------------------------------------------------------------------------------------

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "subtle";

const BUTTON: Record<ButtonVariant, string> = {
  primary: "bg-accent text-accent-fg hover:bg-accent-strong shadow-sm disabled:opacity-50",
  secondary: "bg-surface text-text border border-line hover:bg-surface-2 hover:border-line-strong disabled:opacity-50",
  ghost: "text-muted hover:bg-surface-2 hover:text-text disabled:opacity-40",
  danger: "bg-rose-600 text-white hover:bg-rose-700 shadow-sm disabled:opacity-50",
  subtle: "bg-surface-2 text-text hover:bg-surface-3 disabled:opacity-50",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: "xs" | "sm" | "md";
  icon?: IconName;
  iconRight?: IconName;
  busy?: boolean;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "secondary", size = "sm", icon, iconRight, busy, className, children, disabled, type = "button", ...rest },
  ref,
) {
  const sizing =
    size === "xs" ? "h-7 px-2 text-xs gap-1" : size === "md" ? "h-10 px-4 text-sm gap-2" : "h-8 px-3 text-sm gap-1.5";
  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || busy}
      className={cx(
        "inline-flex shrink-0 items-center justify-center rounded-lg font-medium whitespace-nowrap transition-colors disabled:cursor-not-allowed",
        sizing,
        BUTTON[variant],
        className,
      )}
      {...rest}
    >
      {busy ? <Spinner size={size === "md" ? 16 : 14} /> : icon ? <Icon name={icon} size={size === "md" ? 16 : 14} /> : null}
      {children}
      {iconRight ? <Icon name={iconRight} size={14} /> : null}
    </button>
  );
});

export function IconButton({
  icon,
  label,
  className,
  active,
  size = 16,
  ...rest
}: { icon: IconName; label: string; active?: boolean; size?: number } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={cx(
        "inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-colors",
        active ? "bg-accent-soft text-accent" : "text-muted hover:bg-surface-2 hover:text-text",
        className,
      )}
      {...rest}
    >
      <Icon name={icon} size={size} />
    </button>
  );
}

// --- layout --------------------------------------------------------------------------------------------

export function Card({
  children,
  className,
  ...rest
}: { children: ReactNode; className?: string } & HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cx("rounded-xl border border-line bg-surface shadow-[0_1px_2px_rgba(15,23,42,0.04)]", className)} {...rest}>
      {children}
    </div>
  );
}

export function CardHeader({
  title,
  subtitle,
  icon,
  actions,
  className,
}: {
  title: ReactNode;
  subtitle?: ReactNode;
  icon?: IconName;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cx("flex flex-wrap items-start justify-between gap-2 border-b border-line px-4 py-3", className)}>
      <div className="flex min-w-0 items-start gap-2.5">
        {icon ? (
          <span className="mt-0.5 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-accent">
            <Icon name={icon} size={15} />
          </span>
        ) : null}
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-text">{title}</h2>
          {subtitle ? <p className="mt-0.5 text-xs text-muted">{subtitle}</p> : null}
        </div>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-1.5">{actions}</div> : null}
    </div>
  );
}

export function PageHeader({
  title,
  description,
  icon,
  actions,
}: {
  title: string;
  description?: ReactNode;
  icon: IconName;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div className="flex min-w-0 items-center gap-3">
        <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent text-accent-fg shadow-sm">
          <Icon name={icon} size={20} />
        </span>
        <div className="min-w-0">
          <h1 className="text-lg font-semibold tracking-tight text-text sm:text-xl">{title}</h1>
          {description ? <p className="text-sm text-muted">{description}</p> : null}
        </div>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

// --- badges --------------------------------------------------------------------------------------------

const TONES: Record<Tone, string> = {
  neutral: "bg-slate-100 text-slate-700 ring-slate-200 dark:bg-slate-800 dark:text-slate-200 dark:ring-slate-700",
  accent: "bg-teal-50 text-teal-800 ring-teal-200 dark:bg-teal-950 dark:text-teal-200 dark:ring-teal-800",
  ok: "bg-emerald-50 text-emerald-800 ring-emerald-200 dark:bg-emerald-950 dark:text-emerald-200 dark:ring-emerald-800",
  warn: "bg-amber-50 text-amber-900 ring-amber-200 dark:bg-amber-950 dark:text-amber-200 dark:ring-amber-800",
  bad: "bg-rose-50 text-rose-800 ring-rose-200 dark:bg-rose-950 dark:text-rose-200 dark:ring-rose-800",
  info: "bg-sky-50 text-sky-800 ring-sky-200 dark:bg-sky-950 dark:text-sky-200 dark:ring-sky-800",
  violet: "bg-violet-50 text-violet-800 ring-violet-200 dark:bg-violet-950 dark:text-violet-200 dark:ring-violet-800",
};

export const DOT: Record<Tone, string> = {
  neutral: "bg-slate-400",
  accent: "bg-teal-500",
  ok: "bg-emerald-500",
  warn: "bg-amber-500",
  bad: "bg-rose-500",
  info: "bg-sky-500",
  violet: "bg-violet-500",
};

export function Badge({
  tone = "neutral",
  children,
  icon,
  dot,
  title,
  className,
}: {
  tone?: Tone;
  children: ReactNode;
  icon?: IconName;
  dot?: boolean;
  title?: string;
  className?: string;
}) {
  return (
    <span
      title={title}
      className={cx(
        "inline-flex max-w-full items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-medium whitespace-nowrap ring-1 ring-inset",
        TONES[tone],
        className,
      )}
    >
      {dot ? <span className={cx("h-1.5 w-1.5 rounded-full", DOT[tone])} /> : null}
      {icon ? <Icon name={icon} size={12} /> : null}
      <span className="truncate">{children}</span>
    </span>
  );
}

export function Kbd({ children }: { children: ReactNode }) {
  return (
    <kbd className="inline-flex h-5 min-w-5 items-center justify-center rounded border border-line bg-surface-2 px-1 font-mono text-[10px] text-muted">
      {children}
    </kbd>
  );
}

// --- stats ---------------------------------------------------------------------------------------------

export function Stat({
  label,
  value,
  hint,
  tone,
  icon,
  className,
}: {
  label: ReactNode;
  value: ReactNode;
  hint?: ReactNode;
  tone?: Tone;
  icon?: IconName;
  className?: string;
}) {
  return (
    <div className={cx("min-w-0 rounded-lg border border-line bg-surface px-3 py-2.5", className)}>
      <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
        {icon ? <Icon name={icon} size={13} /> : null}
        <span className="truncate">{label}</span>
        {tone ? <span className={cx("ml-auto h-2 w-2 shrink-0 rounded-full", DOT[tone])} /> : null}
      </div>
      <div className="mt-1 truncate text-lg font-semibold tabular-nums text-text">{value}</div>
      {hint ? <div className="mt-0.5 truncate text-xs text-subtle">{hint}</div> : null}
    </div>
  );
}

export function Meter({ value, tone = "accent", label }: { value: number; tone?: Tone; label?: string }) {
  const pct = Math.max(0, Math.min(100, value * 100));
  return (
    <div
      className="h-1.5 w-full overflow-hidden rounded-full bg-surface-3"
      role="meter"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(pct)}
      aria-label={label}
    >
      <div className={cx("h-full rounded-full transition-[width] duration-500", DOT[tone])} style={{ width: `${pct}%` }} />
    </div>
  );
}

// --- form controls -------------------------------------------------------------------------------------

export function Select({ className, children, ...rest }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cx(
        "h-8 rounded-lg border border-line bg-surface px-2 text-sm text-text hover:border-line-strong disabled:opacity-50",
        className,
      )}
      {...rest}
    >
      {children}
    </select>
  );
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input(
  { className, ...rest },
  ref,
) {
  return (
    <input
      ref={ref}
      className={cx(
        "h-8 rounded-lg border border-line bg-surface px-2.5 text-sm text-text placeholder:text-subtle hover:border-line-strong disabled:opacity-50",
        className,
      )}
      {...rest}
    />
  );
});

export function Toggle({
  checked,
  onChange,
  label,
  disabled,
  description,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  label: ReactNode;
  disabled?: boolean;
  description?: ReactNode;
}) {
  const id = useId();
  return (
    <div className="flex items-start gap-2.5">
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={cx(
          "relative mt-0.5 inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors disabled:cursor-not-allowed disabled:opacity-50",
          checked ? "bg-accent" : "bg-surface-3 ring-1 ring-inset ring-line-strong",
        )}
      >
        <span
          className={cx(
            "inline-block h-4 w-4 rounded-full bg-white shadow transition-transform",
            checked ? "translate-x-[18px]" : "translate-x-0.5",
          )}
        />
      </button>
      <label htmlFor={id} className="min-w-0 cursor-pointer text-sm">
        <span className="font-medium text-text">{label}</span>
        {description ? <span className="block text-xs text-muted">{description}</span> : null}
      </label>
    </div>
  );
}

export function Segmented<T extends string>({
  value,
  options,
  onChange,
  label,
  size = "sm",
  disabled,
}: {
  value: T;
  options: { value: T; label: ReactNode; icon?: IconName; title?: string }[];
  onChange: (value: T) => void;
  label: string;
  size?: "xs" | "sm";
  disabled?: boolean;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-lg border border-line bg-surface-2 p-0.5">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          role="radio"
          aria-checked={value === option.value}
          title={option.title}
          disabled={disabled}
          onClick={() => onChange(option.value)}
          className={cx(
            "inline-flex items-center gap-1 rounded-md font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60",
            size === "xs" ? "h-6 px-2 text-xs" : "h-7 px-2.5 text-xs sm:text-sm",
            value === option.value ? "bg-surface text-text shadow-sm" : "text-muted hover:text-text",
          )}
        >
          {option.icon ? <Icon name={option.icon} size={13} /> : null}
          {option.label}
        </button>
      ))}
    </div>
  );
}

export function Tabs<T extends string>({
  value,
  tabs,
  onChange,
  label,
}: {
  value: T;
  tabs: { value: T; label: ReactNode; icon?: IconName; badge?: ReactNode }[];
  onChange: (value: T) => void;
  label: string;
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKey = (event: ReactKeyboardEvent, index: number) => {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    event.preventDefault();
    const next = (index + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
    const tab = tabs[next];
    if (tab) {
      onChange(tab.value);
      refs.current[next]?.focus();
    }
  };
  return (
    <div role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map((tab, index) => (
        <button
          key={tab.value}
          ref={(el) => {
            refs.current[index] = el;
          }}
          role="tab"
          type="button"
          aria-selected={value === tab.value}
          tabIndex={value === tab.value ? 0 : -1}
          onKeyDown={(e) => onKey(e, index)}
          onClick={() => onChange(tab.value)}
          className={cx(
            "-mb-px inline-flex shrink-0 items-center gap-1.5 border-b-2 px-3 py-2 text-sm font-medium transition-colors",
            value === tab.value ? "border-accent text-text" : "border-transparent text-muted hover:text-text",
          )}
        >
          {tab.icon ? <Icon name={tab.icon} size={14} /> : null}
          {tab.label}
          {tab.badge !== undefined && tab.badge !== null ? (
            <span className="rounded-full bg-surface-3 px-1.5 text-[11px] tabular-nums text-muted">{tab.badge}</span>
          ) : null}
        </button>
      ))}
    </div>
  );
}

// --- feedback states -----------------------------------------------------------------------------------

export function Spinner({ size = 16, className }: { size?: number; className?: string }) {
  return (
    <svg
      className={cx("animate-spin", className)}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden
    >
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.2" strokeWidth="3" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export function Loading({ label = "Loading…", className }: { label?: string; className?: string }) {
  return (
    <div className={cx("flex items-center justify-center gap-2 py-8 text-sm text-muted", className)} role="status">
      <Spinner /> {label}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx("animate-pulse rounded-md bg-surface-3", className)} />;
}

export function Empty({
  icon = "info",
  title,
  children,
  className,
  action,
}: {
  icon?: IconName;
  title: ReactNode;
  children?: ReactNode;
  className?: string;
  action?: ReactNode;
}) {
  return (
    <div className={cx("flex flex-col items-center justify-center gap-2 px-4 py-8 text-center", className)}>
      <span className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-surface-2 text-subtle">
        <Icon name={icon} size={18} />
      </span>
      <div className="text-sm font-medium text-text">{title}</div>
      {children ? <div className="max-w-md text-xs text-muted">{children}</div> : null}
      {action}
    </div>
  );
}

/** Renders the right state for any API error: not available, flag off, missing scope, or a failure. */
export function ErrorState({
  error,
  what,
  onRetry,
  className,
  compact,
}: {
  error: unknown;
  what?: string;
  onRetry?: () => void;
  className?: string;
  compact?: boolean;
}) {
  const session = useSession();
  const [enabling, setEnabling] = useState(false);
  if (isApiError(error) && error.unavailable) {
    return (
      <Empty icon="info" title={`${what ? `${what}: n` : "N"}ot available on this server`} className={className}>
        This build of the API does not provide <code className="font-mono">{error.path}</code> yet. Everything else keeps
        working.
      </Empty>
    );
  }
  if (isApiError(error) && error.flagOff) {
    const flag = error.flagOff;
    const enable = async () => {
      setEnabling(true);
      try {
        await api.putFlags({ [flag]: true }, "enabled from the console");
        toast(`Feature "${flag}" switched on`, "ok");
        session.refreshInfo();
        onRetry?.();
      } catch (err) {
        toast(describeError(err), "bad");
      } finally {
        setEnabling(false);
      }
    };
    return (
      <Empty
        icon="lock"
        title={`The "${flag}" feature is switched off`}
        className={className}
        action={
          session.can("config:write") ? (
            <Button variant="primary" size="sm" icon="zap" busy={enabling} onClick={enable}>
              Switch it on
            </Button>
          ) : null
        }
      >
        {session.can("config:write")
          ? "Feature flags are off by default. You can switch this one on for this server."
          : "Ask an operator or admin to switch it on (Admin, Flags)."}
      </Empty>
    );
  }
  if (isApiError(error) && error.status === 403) {
    return <Locked scope={error.missingScope || undefined} className={className} />;
  }
  if (compact) {
    return (
      <div className={cx("flex items-center gap-2 text-sm text-rose-700 dark:text-rose-300", className)} role="alert">
        <Icon name="alert" size={14} /> {describeError(error)}
        {onRetry ? (
          <Button size="xs" variant="ghost" onClick={onRetry}>
            Retry
          </Button>
        ) : null}
      </div>
    );
  }
  return (
    <Empty
      icon="alert"
      title={what ? `Could not load ${what}` : "Something went wrong"}
      className={className}
      action={
        onRetry ? (
          <Button size="sm" icon="refresh" onClick={onRetry}>
            Retry
          </Button>
        ) : null
      }
    >
      {describeError(error)}
    </Empty>
  );
}

/** Shown in place of content the current persona's role may not see. */
export function Locked({ scope, className, roles }: { scope?: string; className?: string; roles?: string }) {
  const { persona } = useSession();
  return (
    <Empty icon="lock" title="Not available to this role" className={className}>
      {persona ? `The ${persona.role} role` : "This role"} lacks the{" "}
      <code className="font-mono">{scope ?? "required"}</code> scope.{" "}
      {roles ? `Switch persona to ${roles}.` : "Switch persona in the header to an operator, auditor or admin."}
    </Empty>
  );
}

/** Children only when the persona holds `scope`; otherwise the locked state. */
export function RequireScope({
  scope,
  children,
  roles,
  className,
}: {
  scope: string;
  children: ReactNode;
  roles?: string;
  className?: string;
}) {
  const { can, whoami } = useSession();
  if (!whoami) return <Loading />;
  if (!can(scope)) return <Locked scope={scope} roles={roles} className={className} />;
  return <>{children}</>;
}

// --- overlays ------------------------------------------------------------------------------------------

function useEscape(open: boolean, onClose: () => void) {
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
}

function useFocusOnOpen(open: boolean) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement as HTMLElement | null;
    const timer = window.setTimeout(() => {
      const target = ref.current?.querySelector<HTMLElement>("[data-autofocus]") ?? ref.current;
      target?.focus();
    }, 20);
    return () => {
      window.clearTimeout(timer);
      previous?.focus?.();
    };
  }, [open]);
  return ref;
}

export function Drawer({
  open,
  onClose,
  title,
  subtitle,
  children,
  width = "max-w-xl",
  actions,
}: {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  subtitle?: ReactNode;
  children: ReactNode;
  width?: string;
  actions?: ReactNode;
}) {
  useEscape(open, onClose);
  const ref = useFocusOnOpen(open);
  if (!open) return null;
  return createPortal(
    <div className="fixed inset-0 z-50 flex justify-end" role="presentation">
      <div className="absolute inset-0 bg-slate-950/40 backdrop-blur-[1px] animate-fade-in" onClick={onClose} />
      <div
        ref={ref}
        role="dialog"
        aria-modal="true"
        tabIndex={-1}
        className={cx("relative flex h-full w-full flex-col border-l border-line bg-surface shadow-2xl animate-fade-in", width)}
      >
        <div className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold text-text">{title}</div>
            {subtitle ? <div className="mt-0.5 truncate text-xs text-muted">{subtitle}</div> : null}
          </div>
          <div className="flex items-center gap-1">
            {actions}
            <IconButton icon="x" label="Close" onClick={onClose} data-autofocus />
          </div>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-3">{children}</div>
      </div>
    </div>,
    document.body,
  );
}

export function Modal({
  open,
  onClose,
  title,
  children,
  footer,
  width = "max-w-lg",
}: {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  width?: string;
}) {
  useEscape(open, onClose);
  const ref = useFocusOnOpen(open);
  if (!open) return null;
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto p-4 pt-[10vh]" role="presentation">
      <div className="fixed inset-0 bg-slate-950/50 backdrop-blur-[1px] animate-fade-in" onClick={onClose} />
      <div
        ref={ref}
        role="dialog"
        aria-modal="true"
        tabIndex={-1}
        className={cx("relative w-full rounded-xl border border-line bg-surface shadow-2xl animate-fade-in", width)}
      >
        <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
          <div className="text-sm font-semibold text-text">{title}</div>
          <IconButton icon="x" label="Close" onClick={onClose} />
        </div>
        <div className="px-4 py-3">{children}</div>
        {footer ? <div className="flex justify-end gap-2 border-t border-line px-4 py-3">{footer}</div> : null}
      </div>
    </div>,
    document.body,
  );
}

/** A confirm dialog for irreversible or risky actions. */
export function Confirm({
  open,
  title,
  children,
  confirmLabel = "Confirm",
  danger,
  busy,
  onConfirm,
  onClose,
}: {
  open: boolean;
  title: ReactNode;
  children: ReactNode;
  confirmLabel?: string;
  danger?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant={danger ? "danger" : "primary"} busy={busy} onClick={onConfirm} data-autofocus>
            {confirmLabel}
          </Button>
        </>
      }
    >
      <div className="text-sm text-muted">{children}</div>
    </Modal>
  );
}

/** Hover / focus card anchored to its trigger. Opens on hover after a short delay, or on click. */
export function HoverCard({
  trigger,
  children,
  width = 360,
  onOpen,
}: {
  trigger: (props: { onMouseEnter: () => void; onMouseLeave: () => void; onFocus: () => void; onBlur: () => void; ref: (el: HTMLElement | null) => void; "aria-expanded": boolean }) => ReactNode;
  children: ReactNode;
  width?: number;
  onOpen?: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [pos, setPos] = useState<{ left: number; top: number; above: boolean } | null>(null);
  const anchor = useRef<HTMLElement | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const show = () => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      const rect = anchor.current?.getBoundingClientRect();
      if (!rect) return;
      const left = Math.max(8, Math.min(window.innerWidth - width - 8, rect.left + rect.width / 2 - width / 2));
      const above = rect.bottom + 260 > window.innerHeight && rect.top > 280;
      setPos({ left, top: above ? rect.top - 6 : rect.bottom + 6, above });
      setOpen(true);
      onOpen?.();
    }, 180);
  };
  const hide = () => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setOpen(false), 160);
  };
  useEffect(() => () => window.clearTimeout(timer.current), []);
  return (
    <>
      {trigger({
        onMouseEnter: show,
        onMouseLeave: hide,
        onFocus: show,
        onBlur: hide,
        ref: (el) => {
          anchor.current = el;
        },
        "aria-expanded": open,
      })}
      {open && pos
        ? createPortal(
            <div
              role="tooltip"
              onMouseEnter={() => window.clearTimeout(timer.current)}
              onMouseLeave={hide}
              style={{
                left: pos.left,
                top: pos.top,
                width,
                transform: pos.above ? "translateY(-100%)" : undefined,
              }}
              className="fixed z-[60] max-h-[60vh] overflow-y-auto rounded-xl border border-line bg-surface p-3 text-sm shadow-xl animate-fade-in"
            >
              {children}
            </div>,
            document.body,
          )
        : null}
    </>
  );
}

export function SectionTitle({ children, className }: { children: ReactNode; className?: string }) {
  return <h3 className={cx("mb-2 text-xs font-semibold tracking-wide text-muted uppercase", className)}>{children}</h3>;
}

export function KeyValue({ rows, className }: { rows: [ReactNode, ReactNode][]; className?: string }) {
  return (
    <dl className={cx("grid grid-cols-[minmax(0,9rem)_1fr] gap-x-3 gap-y-1.5 text-sm", className)}>
      {rows.map(([k, v], i) => (
        <div key={i} className="contents">
          <dt className="truncate text-muted">{k}</dt>
          <dd className="min-w-0 break-words text-text">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Mono({ children, className }: { children: ReactNode; className?: string }) {
  return <code className={cx("font-mono text-[0.8em] break-all", className)}>{children}</code>;
}
