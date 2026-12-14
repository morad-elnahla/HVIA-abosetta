import * as Dialog from "@radix-ui/react-dialog";
import * as Popover from "@radix-ui/react-popover";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
import { type ReactNode, type ComponentProps, useState } from "react";
import { X, ChevronDown, Check, SearchX, AlertCircle } from "lucide-react";

const variants = cva("btn", {
  variants: {
    variant: { default: "primary", outline: "outlineBtn", ghost: "ghost" },
    size: { default: "", sm: "small", icon: "iconBtn" },
  },
  defaultVariants: { variant: "outline", size: "default" },
});
type ButtonProps = ComponentProps<"button"> &
  VariantProps<typeof variants> & { asChild?: boolean };
export function Button({
  className,
  asChild,
  variant,
  size,
  ...props
}: ButtonProps) {
  const Root = asChild ? Slot : "button";
  return (
    <Root
      data-slot="button"
      className={twMerge(variants({ variant, size }), className)}
      {...props}
    />
  );
}
export function Modal({
  title,
  children,
  close,
  drawer = false,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
  drawer?: boolean;
}) {
  return (
    <Dialog.Root
      open
      onOpenChange={(v) => {
        if (!v) close();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="shade" />
        <Dialog.Content
          className={drawer ? "drawer" : "modal"}
          dir="rtl"
          aria-describedby={undefined}
        >
          <div className={drawer ? "drawerClose" : "between modalHeading"}>
            <Dialog.Title className={drawer ? "sr-only" : ""}>
              {title}
            </Dialog.Title>
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" aria-label="إغلاق">
                <X />
              </Button>
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function Pop({
  trigger,
  children,
  align = "center",
  className = "",
}: {
  trigger: ReactNode;
  children: (close: () => void) => ReactNode;
  align?: "start" | "center" | "end";
  className?: string;
}) {
  const [open, set] = useState(false);
  return (
    <Popover.Root open={open} onOpenChange={set}>
      <Popover.Trigger asChild>{trigger}</Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          dir="rtl"
          className={"pop " + className}
          align={align}
          sideOffset={8}
          collisionPadding={12}
        >
          {children(() => set(false))}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
export function Select({
  value,
  choices,
  change,
  icon,
  small = false,
  label,
}: {
  value: string;
  choices: Record<string, string>;
  change: (id: string) => void;
  icon?: ReactNode;
  small?: boolean;
  label: string;
}) {
  return (
    <Pop
      trigger={
        <Button
          size={small ? "sm" : "default"}
          aria-label={label + "، " + choices[value]}
        >
          {icon}
          <span>{choices[value]}</span>
          <ChevronDown className="chev" />
        </Button>
      }
    >
      {(close) => (
        <div className="options">
          {Object.entries(choices).map(([k, v]) => (
            <button
              className={value === k ? "selected" : ""}
              key={k}
              onClick={() => {
                change(k);
                close();
              }}
            >
              {v}
              {value === k && <Check />}
            </button>
          ))}
        </div>
      )}
    </Pop>
  );
}
export function Logo() {
  return (
    <div className="logo">
      <img src="/mark.svg" alt="" />
      <span>
        أبو ستة<small>ABO SETTA</small>
      </span>
    </div>
  );
}
export function Waves() {
  return (
    <svg className="waves" viewBox="0 0 300 200" fill="none" aria-hidden="true">
      {Array.from({ length: 29 }, (_, i) => (
        <path
          key={i}
          d={`M-20 ${150 - i * 3} C 90 ${206 - i * 5}, 180 ${-50 + i * 8}, 330 ${45 + i * 5}`}
          stroke="currentColor"
          strokeWidth=".65"
        />
      ))}
    </svg>
  );
}
export function Empty({
  text = "لا توجد نتائج لهذه الفترة",
  children,
  error = false,
}: {
  text?: string;
  children?: ReactNode;
  error?: boolean;
}) {
  return (
    <div className="empty" role="status">
      {error ? <AlertCircle /> : <SearchX />}
      <h3>{text}</h3>
      {children}
    </div>
  );
}
export function Loading() {
  return (
    <div role="status" aria-label="جارٍ تحميل البيانات" className="skeleton">
      <div />
      <div />
      <div />
    </div>
  );
}
