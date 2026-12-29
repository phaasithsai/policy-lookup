import "./style.css";
export const metadata = {icons:{icon:"/policy-tab.png",apple:"/apple-touch-icon.png"},title: "Policy Lookup", description: "Search your support policy library."};
export default function Layout({children}) {
  return <html lang="en"><body>{children}</body></html>;
}
