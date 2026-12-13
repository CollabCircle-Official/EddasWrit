import "./globals.css";

export const metadata = {
  title: "Edda's Writ",
  description: "A research game about testimony, memory, and authority.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
