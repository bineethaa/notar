import AppKit
import WebKit
import EventKit
import UniformTypeIdentifiers

final class App: NSObject, NSApplicationDelegate, WKScriptMessageHandler, WKNavigationDelegate {
    let calendars=EKEventStore()
    var window: NSWindow!
    var web: WKWebView!
    var item: NSStatusItem!
    var busy = false
    var daily = false
    var next: Double = 0
    var quitting = false
    var edited = false
    var currentTask: Process?
    var catalogTask: Process?
    var indexTask: Process?
    var didLaunch=false
    var graphOwnsScreen=false
    var vaultID = ""
    var canStop = false
    let resources = Bundle.main.resourceURL!.absoluteURL
    let login = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/LaunchAgents/local.notar.daily.plist")

    func applicationDidFinishLaunching(_ notification: Notification) {
        let config = WKWebViewConfiguration()
        config.userContentController.add(self, name: "desk")
        web = WKWebView(frame: .zero, configuration: config)
        web.navigationDelegate = self
        window = NSWindow(contentRect: NSRect(x:0,y:0,width:1210,height:790),
                          styleMask:[.titled,.closable,.resizable,.miniaturizable], backing:.buffered, defer:false)
        window.title = "Notar"
        window.appearance=NSAppearance(named:.darkAqua)
        window.titlebarSeparatorStyle = .none
        window.backgroundColor=NSColor(srgbRed:0.055,green:0.055,blue:0.071,alpha:1)
        window.minSize = NSSize(width:940,height:680)
        window.isReleasedWhenClosed = false
        window.contentView = web
        window.center()
        window.setFrameAutosaveName("Notar Workspace")
        window.collectionBehavior.insert(.fullScreenPrimary)
        NotificationCenter.default.addObserver(forName:NSWindow.didExitFullScreenNotification, object:window, queue:.main) { [weak self] _ in
            self?.graphOwnsScreen=false
            self?.web.evaluateJavaScript("window.leaveGraphScreen?.()")
        }
        item = NSStatusBar.system.statusItem(withLength:NSStatusItem.variableLength)
        item.button?.image = NSImage(systemSymbolName:"tray.full",accessibilityDescription:"Notar")
        let menu = NSMenu()
        menu.addItem(withTitle:"Open Notar",action:#selector(show),keyEquivalent:"")
        menu.addItem(withTitle:"Quick capture",action:#selector(capture),keyEquivalent:"j")
        menu.addItem(withTitle:"Scan without filing",action:#selector(scan),keyEquivalent:"")
        menu.addItem(.separator())
        menu.addItem(withTitle:"Quit Notar",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        item.menu = menu
        let bar = NSMenu()
        let appMenu = bar.addItem(withTitle:"Notar",action:nil,keyEquivalent:"")
        appMenu.submenu = menu.copy() as? NSMenu
        let edit = bar.addItem(withTitle:"Edit",action:nil,keyEquivalent:"")
        edit.submenu = NSMenu(title:"Edit")
        for (label,key,action) in [("Cut","x","cut:"),("Copy","c","copy:"),("Paste","v","paste:"),("Select All","a","selectAll:"),("Undo","z","undo:"),("Redo","Z","redo:")] {
            edit.submenu?.addItem(withTitle:label,action:NSSelectorFromString(action),keyEquivalent:key)
        }
        let view = bar.addItem(withTitle:"View", action:nil, keyEquivalent:"")
        view.submenu = NSMenu(title:"View")
        view.submenu?.addItem(withTitle:"Toggle Sidebar", action:#selector(sidebar), keyEquivalent:"s").keyEquivalentModifierMask = [.command, .control]
        view.submenu?.addItem(withTitle:"Command Palette", action:#selector(palette), keyEquivalent:"p")
        view.submenu?.addItem(withTitle:"Enter Full Screen", action:#selector(NSWindow.toggleFullScreen(_:)), keyEquivalent:"f").keyEquivalentModifierMask = [.command, .control]
        NSApp.mainMenu = bar
        web.loadFileURL(resources.appendingPathComponent("index.html"), allowingReadAccessTo:resources)
        if !CommandLine.arguments.contains("--background") { show() }
        Timer.scheduledTimer(withTimeInterval:60,repeats:true) { [weak self] _ in self?.tick() }
    }
    @objc func show() {
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
    }
    @objc func sidebar() { web.evaluateJavaScript("window.notarSidebar?.()") }
    @objc func palette() { show(); web.evaluateJavaScript("window.notarPalette?.()") }
    @objc func capture() { show(); deliver(["quickCapture":true]) }
    @objc func scan() { show(); run(["op":"scan"]) }
    func applicationShouldHandleReopen(_ sender:NSApplication, hasVisibleWindows flag:Bool) -> Bool {
        show(); return true
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication) -> Bool { false }
    func applicationShouldTerminate(_ sender:NSApplication) -> NSApplication.TerminateReply {
        if edited {
            let dialog=NSAlert()
            dialog.messageText="Discard unsaved changes?"
            dialog.informativeText="Your current note has unsaved changes."
            dialog.addButton(withTitle:"Keep editing")
            dialog.addButton(withTitle:"Discard and quit")
            show()
            if dialog.runModal() == .alertFirstButtonReturn { return .terminateCancel }
        }
        if busy { quitting = true; return .terminateLater }
        return .terminateNow
    }
    func tick() {
        if daily && !busy && !edited && Date().timeIntervalSince1970 >= next { run(["op":"tick"]) }
    }
    func webView(_ webView:WKWebView, decidePolicyFor action:WKNavigationAction, decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        decisionHandler(action.request.url == resources.appendingPathComponent("index.html") ? .allow : .cancel)
    }
    func setLogin(_ on:Bool) throws {
        if on {
            try FileManager.default.createDirectory(at:login.deletingLastPathComponent(),withIntermediateDirectories:true)
            let plist:[String:Any] = ["Label":"local.notar.daily",
                "ProgramArguments":[Bundle.main.executablePath!, "--background", "--vault-id", vaultID],"RunAtLoad":true]
            try PropertyListSerialization.data(fromPropertyList:plist, format:.xml, options:0).write(to:login,options:.atomic)
        } else if FileManager.default.fileExists(atPath:login.path) {
            try FileManager.default.removeItem(at:login)
        }
    }
    func fetchEvents(_ day:String, connect:Bool) {
        let formatter=DateFormatter()
        formatter.locale=Locale(identifier:"en_US_POSIX")
        formatter.dateFormat="yyyy-MM-dd"
        guard let start=formatter.date(from:day), let end=Calendar.current.date(byAdding:.day,value:1,to:start) else { return }
        let finish: (Bool,Error?) -> Void = { granted,_ in
            DispatchQueue.main.async {
                if !granted {
                    self.deliver(["calendarDenied":true])
                    return
                }
                let range=self.calendars.predicateForEvents(withStart:start,end:end,calendars:nil)
                let events=self.calendars.events(matching:range).sorted{$0.startDate<$1.startDate}.map{ e -> [String:Any] in
                    ["title":e.title ?? "Untitled", "start":e.startDate.timeIntervalSince1970,
                     "end":e.endDate.timeIntervalSince1970,"allDay":e.isAllDay]
                }
                self.deliver(["agenda":events,"eventDay":day])
            }
        }
        let status=EKEventStore.authorizationStatus(for:.event)
        if #available(macOS 14.0,*) {
            if status == .fullAccess { finish(true,nil) }
            else if connect { calendars.requestFullAccessToEvents(completion:finish) }
            else { finish(false,nil) }
        } else {
            if status == .authorized { finish(true,nil) }
            else if connect { calendars.requestAccess(to:.event,completion:finish) }
            else { finish(false,nil) }
        }
    }
    func userContentController(_ c:WKUserContentController,didReceive message:WKScriptMessage) {
        guard message.frameInfo.isMainFrame, let req=message.body as? [String:Any], let op=req["op"] as? String else {return}
        if op=="graphScreen" {
            if req["on"] as? Bool == true {
                if !window.styleMask.contains(.fullScreen) {
                    graphOwnsScreen=true
                    window.toggleFullScreen(nil)
                }
            } else if graphOwnsScreen {
                graphOwnsScreen=false
                if window.styleMask.contains(.fullScreen) { window.toggleFullScreen(nil) }
            }
            return
        }
        if op=="startIndex" { startIndex(); return }
        if op=="pauseIndex" { stopIndex(); return }
        if op=="chooseVault" || op=="makeVault" {
            let panel:NSSavePanel
            if op=="chooseVault" {
                let picker=NSOpenPanel()
                picker.canChooseDirectories=true
                picker.canChooseFiles=false
                panel=picker
            } else {
                panel=NSSavePanel()
                panel.nameFieldStringValue="New vault"
                panel.prompt="Create"
            }
            panel.beginSheetModal(for:window) { response in
                if response == .OK, let url=panel.url {
                    self.run(["op":op=="chooseVault" ? "open_vault":"create_vault","path":url.path])
                }
            }
            return
        }
        if op=="dirty" { edited=req["value"] as? Bool ?? false;return }
        if op=="stop" {
            if canStop, let task=currentTask, task.isRunning { task.interrupt() }
            return
        }
        if op=="calendar", let day=req["date"] as? String {
            fetchEvents(day,connect:req["connect"] as? Bool ?? false)
            return
        }
        if op=="wisprPicker" {
            let panel=NSOpenPanel()
            panel.allowedContentTypes=[.json]
            panel.allowsMultipleSelection=false
            panel.canChooseDirectories=false
            panel.beginSheetModal(for:window) { result in
                if result == .OK, let url=panel.url {
                    self.deliver(["wisprFile":url.path])
                }
            }
            return
        }
        if op=="pick" {
            let panel=NSOpenPanel()
            panel.canChooseFiles=false
            panel.canChooseDirectories=true
            panel.allowsMultipleSelection=false
            panel.beginSheetModal(for:window) { result in
                if result == .OK, let url=panel.url {
                    self.deliver(["picked":url.path])
                }
            }
            return
        }
        if op=="copy", let content=req["content"] as? String {
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(content,forType:.string)
            deliver(["copied":true])
            return
        }
        if op=="reveal", let path=req["path"] as? String {
            NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath:path)])
            return
        }
        run(req)
    }
    func deliver(_ data:[String:Any]) {
        web.callAsyncJavaScript("window.receive(data)",arguments:["data":data],in:nil,in:.page,completionHandler:nil)
    }
    func stopIndex() {
        if let t=indexTask, t.isRunning {t.terminate()}
        indexTask=nil
        deliver(["indexUpdate":vaultID,"running":false,"status":"Paused · resume anytime"])
    }
    func startIndex() {
        let key=vaultID
        guard !key.isEmpty, indexTask==nil else {return}
        let task=Process(), pipe=Pipe()
        task.executableURL=resources.appendingPathComponent("runtime/bin/python3")
        task.arguments=["-B","-m","organizer.full_index",key]
        var env=ProcessInfo.processInfo.environment
        env.removeValue(forKey:"PYTHONHOME")
        env["PYTHONPATH"]=resources.path
        env["PYTHONNOUSERSITE"]="1"
        task.environment=env
        task.currentDirectoryURL=resources
        task.standardInput=FileHandle.nullDevice
        task.standardOutput=pipe
        indexTask=task
        do {try task.run()} catch {
            indexTask=nil
            deliver(["indexUpdate":key,"running":false,"status":"Could not start indexing"])
            return
        }
        deliver(["indexUpdate":key,"running":true,"status":"Starting local index…"])
        DispatchQueue.global(qos:.utility).async {
            while true {
                let bytes=pipe.fileHandleForReading.availableData
                if bytes.isEmpty {break}
                let status=String(decoding:bytes,as:UTF8.self).split(separator:"\n").last.map(String.init) ?? ""
                DispatchQueue.main.async {
                    if self.indexTask === task {self.deliver(["indexUpdate":key,"running":true,"status":status])}
                }
            }
            task.waitUntilExit()
            DispatchQueue.main.async {
                if self.indexTask === task {
                    self.indexTask=nil
                    self.deliver(["indexUpdate":key,"running":false,"status":task.terminationStatus==0 ? "" : "Index interrupted · resume to retry"])
                }
            }
        }
    }
    func refreshCatalog(_ key:String) {
        guard !key.isEmpty, catalogTask == nil else {return}
        let task=Process()
        task.executableURL=resources.appendingPathComponent("runtime/bin/python3")
        task.arguments=["-B","-m","organizer.catalog",key]
        var env=ProcessInfo.processInfo.environment
        env.removeValue(forKey:"PYTHONHOME")
        env["PYTHONPATH"]=resources.path
        env["PYTHONNOUSERSITE"]="1"
        task.environment=env
        task.currentDirectoryURL=resources
        task.standardInput=FileHandle.nullDevice
        task.standardOutput=FileHandle.nullDevice
        task.terminationHandler={ process in
            DispatchQueue.main.async {
                guard self.catalogTask === process else {return}
                self.catalogTask=nil
                if self.vaultID==key {
                    self.deliver(["catalogDone":key,"success":process.terminationStatus==0])
                }
            }
        }
        catalogTask=task
        do {try task.run()} catch {
            catalogTask=nil
            deliver(["catalogDone":key,"success":false])
        }
    }
    func applicationWillTerminate(_ notification:Notification) {
        if indexTask != nil { stopIndex() }
        if let task=catalogTask, task.isRunning {task.terminate()}
    }
    func run(_ req:[String:Any]) {
        guard !busy, let op=req["op"] as? String else {return}
        var req=req
        if op=="vaults" {
            daily=false
            if indexTask != nil { stopIndex() }
            if let task=catalogTask, task.isRunning {task.terminate()}
            catalogTask=nil
            vaultID=""
            if let i=CommandLine.arguments.firstIndex(of:"--vault-id"),CommandLine.arguments.count>i+1, !didLaunch {
                req["resume"]=CommandLine.arguments[i+1]
            }
            didLaunch=true
        }
        if let id=req["vaultID"] as? String, !id.isEmpty { vaultID=id }
        req["vaultID"]=vaultID
        busy=true
        deliver(["progress":op=="tick" ? "Running daily organization…" : "Working…"])
        let task = Process(), output=Pipe(), input=Pipe()
        currentTask=task
        canStop=["index","scan","deep_scan"].contains(op)
        task.executableURL = resources.appendingPathComponent("runtime/bin/python3")
        task.arguments=["-B","-m","organizer.desktop"]
        var env = ProcessInfo.processInfo.environment
        env.removeValue(forKey:"PYTHONHOME")
        env["PYTHONPATH"]=resources.path
        env["PYTHONNOUSERSITE"]="1"
        let resumeID=req["resume"] as? String
        task.environment=env
        task.currentDirectoryURL=resources
        task.standardOutput=output
        task.standardInput=input
        do {
            if op=="daily" { try setLogin(req["on"] as? Bool ?? false) }
            try task.run()
            let payload = try JSONSerialization.data(withJSONObject:req)
            DispatchQueue.global(qos:.utility).async {
                try? input.fileHandleForWriting.write(contentsOf:payload)
                try? input.fileHandleForWriting.close()
            }
        } catch {
            busy=false; deliver(["error":error.localizedDescription]);return
        }
        DispatchQueue.global(qos:.utility).async {
            var buffer=Data()
            var result:[String:Any]=["error":"Notar stopped unexpectedly. Check the configuration and retry."]
            while true {
                let chunk=output.fileHandleForReading.availableData
                if chunk.isEmpty { break }
                let offset = buffer.endIndex
                buffer.append(chunk)
                var scanFrom = offset
                while let newline=buffer[scanFrom...].firstIndex(of:10) {
                    let line=buffer[..<newline]
                    if let value=(try? JSONSerialization.jsonObject(with:line)) as? [String:Any] {
                        if value["progress"] != nil { DispatchQueue.main.async { self.deliver(value) } }
                        else {result=value}
                    }
                    buffer.removeSubrange(...newline)
                    scanFrom = buffer.startIndex
                }
            }
            task.waitUntilExit()
            if let id=resumeID { result["resume"]=id }
            let final=result
            DispatchQueue.main.async {
                self.busy=false
                self.canStop=false
                self.currentTask=nil
                self.deliver(final)
                if let listing=final["listing"] as? [String:Any], listing["refresh"] as? Bool == true {
                    self.refreshCatalog(self.vaultID)
                }
                if let on=final["daily"] as? Bool {
                    self.daily=on
                    self.next=final["due"] as? Double ?? 0
                    self.item.button?.image=NSImage(systemSymbolName:on ? "tray.full.fill" : "tray.full",accessibilityDescription:"Notar")
                    self.item.button?.toolTip=on ? "Notar · Daily filing on" : "Notar · Paused"
                } else if op=="tick" {
                    self.next=Date().timeIntervalSince1970+3600
                }
                if self.quitting { NSApp.reply(toApplicationShouldTerminate:true) }
                else if op=="daily" || op=="status" || op=="home" { self.tick() }
            }
        }
    }
}
let app=NSApplication.shared
let delegate=App()
app.delegate=delegate
app.setActivationPolicy(.regular)
app.run()
