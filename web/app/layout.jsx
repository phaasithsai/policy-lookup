import "./style.css";
export const metadata = {icons:{icon:"/policy-tab.png?v=3",apple:"/apple-touch-icon.png?v=3"},title: "Policy Lookup", description: "Search your support policy library."};
export default function Layout({children}) {
  return <html lang="en"><body>{children}</body></html>;
}
