const origin = "http://localhost:3000";
chrome.action.onClicked.addListener(async tab => {
  try {
    const [selection] = await chrome.scripting.executeScript({
      target: {tabId: tab.id},
      func: () => {
        const text = window.getSelection().toString().trim();
        if (!text || text.length > 12000) {
          alert("Select up to 12,000 characters of case text first.");
          return "";
        }
        return text;
      }
    });
    if (!selection.result) return;
    const tabs = await chrome.tabs.query({currentWindow: true});
    let dest = tabs.find(t=>t.url && new URL(t.url).origin === origin && new URL(t.url).pathname === "/");
    if (!dest) dest = await chrome.tabs.create({url: origin + "/"});
    await chrome.tabs.update(dest.id, {active: true});
    for (let attempt = 0; attempt < 25; attempt++) {
      const current = await chrome.tabs.get(dest.id);
      if (current.status === "complete" && current.url && new URL(current.url).origin === origin) {
        const [sent] = await chrome.scripting.executeScript({
          target: {tabId: dest.id},
          args: [selection.result,origin],
          func: (text, expected) => {
            if(location.origin !== expected || !document.querySelector('[data-case-ready]'))return false;
            window.postMessage({type:'policy-selection',text},expected);
            return true;
          }
        });
        if(sent.result){
          await chrome.action.setBadgeText({text:"",tabId:tab.id});
          await chrome.action.setTitle({title:"Send selection to Policy Lookup",tabId:tab.id});
          return;
        }
      }
      await new Promise(resolve=>setTimeout(resolve,250));
    }
    throw Error("No receiver");
  } catch {
    await chrome.action.setBadgeText({text:"!",tabId:tab.id});
    await chrome.action.setTitle({title:"Select text on a regular webpage and retry.",tabId:tab.id});
  }
});
