import Cocoa
import WebKit

let notebook = URL(string: "http://127.0.0.1:18189/notebooks/")!
let assistant = URL(string: "http://127.0.0.1:18188/?panel")!
let root = try! String(contentsOf: Bundle.main.url(forResource: "project", withExtension: "txt")!, encoding: .utf8)
    .trimmingCharacters(in: .newlines)

final class Desktop: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate, WKScriptMessageHandler, NSToolbarDelegate {
    let window = NSWindow(contentRect: NSMakeRect(0,0,1400,880), styleMask: [.titled,.closable,.resizable,.miniaturizable], backing: .buffered, defer: false)
    let book = WKWebView()
    let agent = WKWebView()
    let record = WKWebView()
    var activeRecord: String?
    let separator = NSView()
    var width: NSLayoutConstraint!
    var pending = Set<URL>()
    let toggle = NSButton(title: "科研 Agent", target: nil, action: #selector(toggleAgent))
    let tools = ["引用选文", "科研 Agent"].map { NSToolbarItem.Identifier($0) }

    func applicationDidFinishLaunching(_ note: Notification) {
        let menu = NSMenu()
        let main = NSMenu()
        main.addItem(withTitle: "退出 F-Scientist", action:#selector(NSApplication.terminate(_:)), keyEquivalent:"q")
        menu.addItem(withTitle:"", action:nil, keyEquivalent:"").submenu = main
        let edit = NSMenu(title:"编辑")
        for (label, action, key) in [("撤销","undo:","z"),("重做","redo:","Z"),("剪切","cut:","x"),("复制","copy:","c"),("粘贴","paste:","v"),("全选","selectAll:","a")] {
            edit.addItem(withTitle:label, action:Selector(action), keyEquivalent:key)
        }
        menu.addItem(withTitle:"", action:nil, keyEquivalent:"").submenu = edit
        let view = NSMenu(title:"显示")
        view.addItem(withTitle:"显示或隐藏科研 Agent",action:#selector(toggleAgent),keyEquivalent:"j").target = self
        view.addItem(withTitle:"引用选文",action:#selector(quote),keyEquivalent:"k").target = self
        view.addItem(withTitle:"重新连接",action:#selector(connect),keyEquivalent:"r").target = self
        view.addItem(withTitle:"关闭窗口",action:#selector(NSWindow.performClose(_:)),keyEquivalent:"w")
        menu.addItem(withTitle:"", action:nil, keyEquivalent:"").submenu = view
        NSApp.mainMenu = menu
        window.title = "F-Scientist"
        window.minSize = NSSize(width:1000,height:640)
        window.isReleasedWhenClosed = false
        let toolbar = NSToolbar(identifier:"Workspace")
        toolbar.delegate = self
        toolbar.displayMode = .iconOnly
        window.toolbar = toolbar
        window.toolbarStyle = .unifiedCompact
        let container = window.contentView!
        separator.wantsLayer = true
        separator.layer?.backgroundColor = NSColor.separatorColor.cgColor
        for item in [book,separator,agent,record] as [NSView] {
            item.translatesAutoresizingMaskIntoConstraints = false
            container.addSubview(item)
            item.topAnchor.constraint(equalTo:container.topAnchor).isActive = true
            item.bottomAnchor.constraint(equalTo:container.bottomAnchor).isActive = true
        }
        width = agent.widthAnchor.constraint(equalToConstant:390)
        NSLayoutConstraint.activate([book.leadingAnchor.constraint(equalTo:container.leadingAnchor),
            book.trailingAnchor.constraint(equalTo:separator.leadingAnchor),separator.widthAnchor.constraint(equalToConstant:1),
            agent.leadingAnchor.constraint(equalTo:separator.trailingAnchor),agent.trailingAnchor.constraint(equalTo:container.trailingAnchor),width])
        record.isHidden = true
        NSLayoutConstraint.activate([record.leadingAnchor.constraint(equalTo:book.leadingAnchor),
            record.trailingAnchor.constraint(equalTo:book.trailingAnchor)])
        for web in [agent,record] {
            web.configuration.userContentController.add(self, name:"workspace")
        }
        for web in [book,agent,record] {
            web.navigationDelegate = self
            web.uiDelegate = self
        }
        let frame = NSScreen.main!.visibleFrame
        window.setContentSize(NSSize(width:min(1530,frame.width*0.96),height:min(990,frame.height*0.89)))
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        connect()
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication) -> Bool { true }
    func toolbarDefaultItemIdentifiers(_ toolbar:NSToolbar) -> [NSToolbarItem.Identifier] { [.flexibleSpace] + tools }
    func toolbarAllowedItemIdentifiers(_ toolbar:NSToolbar) -> [NSToolbarItem.Identifier] { toolbarDefaultItemIdentifiers(toolbar) }
    func toolbar(_ toolbar:NSToolbar, itemForItemIdentifier id:NSToolbarItem.Identifier, willBeInsertedIntoToolbar flag:Bool) -> NSToolbarItem? {
        let item = NSToolbarItem(itemIdentifier:id)
        let isQuote = id == tools.first
        let button = isQuote ? NSButton(title:"引用选文",target:self,action:#selector(quote)) : toggle
        button.target = self
        button.image = NSImage(systemSymbolName:isQuote ? "text.quote" : "sidebar.right",accessibilityDescription:nil)
        button.imagePosition = .imageLeading
        button.bezelStyle = .texturedRounded
        button.toolTip = isQuote ? "把选中的笔记加入提问框（⌘K）" : "显示或隐藏科研 Agent（⌘J）"
        item.view = button
        item.label = id.rawValue
        return item
    }
    @objc func toggleAgent() {
        agent.isHidden.toggle()
        width.constant = agent.isHidden ? 0 : 390
        separator.isHidden = agent.isHidden
        toggle.title = agent.isHidden ? "显示 Agent" : "科研 Agent"
    }
    func notice(_ message:String) {
        let alert = NSAlert()
        alert.messageText = message
        alert.beginSheetModal(for:window)
    }
    @objc func quote() {
        let source = record.isHidden ? book : record
        source.evaluateJavaScript("window.getSelection().toString().trim().slice(0,5001)") { value,_ in
            guard let text = value as? String, !text.isEmpty else { self.notice("请先在笔记中选中要讨论的文字。"); return }
            if self.agent.isHidden { self.toggleAgent() }
            self.agent.callAsyncJavaScript("return window.addQuote(text)", arguments:["text":text], in:nil, in:.page) { result in
                switch result {
                case .success(let ok) where ok as? Bool == true: self.window.makeFirstResponder(self.agent)
                case .success: self.notice("提问最多 5000 字，请缩短选文。")
                case .failure: self.notice("科研 Agent 尚未就绪，请稍后再试。")
                }
            }
        }
    }
    // Only the local assistant can select an experiment. Keep the editor mounted,
    // so returning to the notebook preserves unsaved edits and the scroll position.
    func userContentController(_ controller:WKUserContentController, didReceive message:WKScriptMessage) {
        let origin = message.frameInfo.securityOrigin
        guard message.frameInfo.isMainFrame, origin.protocol == "http",
              origin.host == "127.0.0.1", origin.port == 18188,
              let event = message.body as? [String:String], let action = event["action"] else { return }
        if message.webView === agent && action == "select" {
            activeRecord = event["id"]
        } else if message.webView === agent && action == "open",
                  let id = event["id"], id == activeRecord,
                  id.range(of:"^(r[0-9a-f]{32}|ni-al-1200k)$",options:.regularExpression) != nil {
            record.load(URLRequest(url:URL(string:"http://127.0.0.1:18188/?record#"+id)!))
            book.isHidden = true
            record.isHidden = false
            return
        } else if message.webView !== record || action != "close" { return }
        record.isHidden = true
        book.isHidden = false
    }
    @objc func connect() {
        if !pending.isEmpty { return }
        let task = Process()
        task.executableURL = URL(fileURLWithPath:"/bin/bash")
        task.arguments = [root+"/scripts/studio.sh","--desktop"]
        task.terminationHandler = { process in
            if process.terminationStatus != 0 {
                DispatchQueue.main.async { self.notice("启动失败，请检查项目路径和本机权限，然后在“显示”菜单中重新连接。") }
            }
        }
        do { try task.run() } catch { notice(error.localizedDescription); return }
        for (web,url) in [(book,notebook),(agent,assistant)] where web.url?.host == nil {
            pending.insert(url)
            web.loadHTMLString("<body style='font:14px system-ui;color:#666;padding:28px'>正在启动"+(url == notebook ? "笔记本" : "科研 Agent")+"…</body>",baseURL:nil)
            waitFor(web,url,180)
        }
    }
    func waitFor(_ web:WKWebView,_ url:URL,_ attempts:Int) {
        var request = URLRequest(url:url,cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:2)
        if url == assistant { request.url = URL(string:"http://127.0.0.1:18188/api") }
        URLSession.shared.dataTask(with:request) { _,response,_ in
            DispatchQueue.main.async {
                if (response as? HTTPURLResponse)?.statusCode == 200 {
                    self.pending.remove(url)
                    web.load(URLRequest(url:url))
                } else if attempts > 0 {
                    DispatchQueue.main.asyncAfter(deadline:.now()+1) { self.waitFor(web,url,attempts-1) }
                } else {
                    self.pending.remove(url)
                    web.loadHTMLString("<body style='font:15px system-ui;padding:28px'>服务未启动。请检查 Docker 和项目路径，按 ⌘R 重新连接。</body>",baseURL:nil)
                }
            }
        }.resume()
    }
    func webView(_ web:WKWebView, decidePolicyFor action:WKNavigationAction, decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        guard let url = action.request.url else { decisionHandler(.cancel);return }
        if web === book && action.shouldPerformDownload && url.scheme == "blob" {
            decisionHandler(.download);return
        }
        if url.scheme == "about" { decisionHandler(.allow);return }
        if (url.scheme == "http" || url.scheme == "https") {
            if url.scheme == "http", url.host == "127.0.0.1", url.port == (web === book ? notebook.port : assistant.port), action.targetFrame != nil {
                decisionHandler(.allow);return
            }
            if action.navigationType == .linkActivated {
                if let chrome = NSWorkspace.shared.urlForApplication(withBundleIdentifier:"com.google.Chrome") {
                    NSWorkspace.shared.open([url],withApplicationAt:chrome,configuration:NSWorkspace.OpenConfiguration(),completionHandler:nil)
                } else { NSWorkspace.shared.open(url) }
            }
        }
        decisionHandler(.cancel)
    }
    func webView(_ web:WKWebView, navigationAction:WKNavigationAction, didBecome download:WKDownload) {
        download.delegate = self
    }
    func download(_ download:WKDownload, decideDestinationUsing response:URLResponse, suggestedFilename:String, completionHandler:@escaping (URL?)->Void) {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = suggestedFilename
        panel.beginSheetModal(for:window) { completionHandler($0 == .OK ? panel.url : nil) }
    }
    func download(_ download:WKDownload, didFailWithError error:Error, resumeData:Data?) {
        if (error as NSError).code != NSURLErrorCancelled { notice("保存失败，"+error.localizedDescription) }
    }
    func webView(_ web:WKWebView, runOpenPanelWith parameters:WKOpenPanelParameters, initiatedByFrame frame:WKFrameInfo, completionHandler:@escaping ([URL]?)->Void) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.beginSheetModal(for:window) { completionHandler($0 == .OK ? panel.urls : nil) }
    }
}
let app = NSApplication.shared
let desktop = Desktop()
app.setActivationPolicy(.regular)
app.delegate = desktop
app.run()
