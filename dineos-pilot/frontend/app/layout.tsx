import "./globals.css";
export const metadata = { title: "DineOS" };
export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body><main className="mx-auto max-w-xl p-4">{children}</main></body></html>;
}
