// krhook: version.dll proxy for KiriKiri Z (x86).
// Captures the engine's iTVPFunctionExporter (via the first plugin V2Link), then,
// on the main thread, runs batches of commands from _tl\dump\names.txt when
// _tl\dump\go appears:
//   <storage name>   -> resolve with Storages.getPlacedPath and dump decrypted bytes to _tl\dump\out\
//   !<tjs expr>      -> evaluate, write string result
//   @<tjs body>      -> evaluate as function body (use return), write string result
// Results: _tl\dump\result.txt, then _tl\dump\done is created.
// Patch mode: an inline hook on the engine's internal TVPCreateStream (every storage open goes
// through it) redirects reads of any file whose name exists in _tl\patch\ to that local file.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <objidl.h>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

// ---------------- version.dll forwarding ----------------
extern "C" FARPROC g_ver[17] = {};
static const char* const kVerNames[17] = {
    "GetFileVersionInfoA", "GetFileVersionInfoByHandle", "GetFileVersionInfoExA",
    "GetFileVersionInfoExW", "GetFileVersionInfoSizeA", "GetFileVersionInfoSizeExA",
    "GetFileVersionInfoSizeExW", "GetFileVersionInfoSizeW", "GetFileVersionInfoW",
    "VerFindFileA", "VerFindFileW", "VerInstallFileA", "VerInstallFileW",
    "VerLanguageNameA", "VerLanguageNameW", "VerQueryValueA", "VerQueryValueW"};

#define FWD(i, n) \
    extern "C" __declspec(naked) void fwd_##n() { __asm { jmp dword ptr [g_ver + (i) * 4] } }
FWD(0, GetFileVersionInfoA)
FWD(1, GetFileVersionInfoByHandle)
FWD(2, GetFileVersionInfoExA)
FWD(3, GetFileVersionInfoExW)
FWD(4, GetFileVersionInfoSizeA)
FWD(5, GetFileVersionInfoSizeExA)
FWD(6, GetFileVersionInfoSizeExW)
FWD(7, GetFileVersionInfoSizeW)
FWD(8, GetFileVersionInfoW)
FWD(9, VerFindFileA)
FWD(10, VerFindFileW)
FWD(11, VerInstallFileA)
FWD(12, VerInstallFileW)
FWD(13, VerLanguageNameA)
FWD(14, VerLanguageNameW)
FWD(15, VerQueryValueA)
FWD(16, VerQueryValueW)

// ---------------- KiriKiri exporter ABI ----------------
struct iTVPFunctionExporter {
    virtual bool __cdecl QueryFunctions(const wchar_t** name, void** function, unsigned count) = 0;
    virtual bool __cdecl QueryFunctionsByNarrowString(const char** name, void** function, unsigned count) = 0;
};
using V2LinkFn = HRESULT(__stdcall*)(iTVPFunctionExporter*);
using StrCtorFn = void(__stdcall*)(void* self, const wchar_t* s);
using ObjFn = void(__stdcall*)(void* self);
using VarAsStrFn = void*(__stdcall*)(const void* self);
using ExecExprFn = void(__stdcall*)(const void* expr, void* result);
using CreateIStreamFn = IStream*(__stdcall*)(const void* name, unsigned flags);

static const char* kFuncNames[] = {
    "tTJSString::tTJSString(const tjs_char *)",
    "tTJSString::~ tTJSString()",
    "tTJSVariant::tTJSVariant()",
    "tTJSVariant::~ tTJSVariant()",
    "tTJSVariantString * tTJSVariant::AsStringNoAddRef() const",
    "void ::TVPExecuteExpression(const ttstr &,tTJSVariant *)",
    "IStream * ::TVPCreateIStream(const ttstr &,tjs_uint32)",
};

static struct {
    std::wstring dir;  // ...\_tl\dump\ (trailing slash)
    bool dumpOn = false;
    std::unordered_map<std::wstring, std::wstring> patch;  // lower-case file name -> krkr local path
    iTVPFunctionExporter* exporter = nullptr;
    V2LinkFn pendingV2Link = nullptr;
    DWORD mainTid = 0;
    bool ready = false, busy = false, initDone = false;
    DWORD lastPoll = 0, lastInitPoll = 0;
    decltype(&GetProcAddress) origGPA = nullptr;
    decltype(&PeekMessageW) origPeek = nullptr;
    union {
        void* fn[7];
        struct {
            StrCtorFn strCtor;
            ObjFn strDtor, varCtor, varDtor;
            VarAsStrFn varAsStr;
            ExecExprFn execExpr;
            CreateIStreamFn createIStream;
        };
    };
} g;

static std::string ToUtf8(const std::wstring& w) {
    if (w.empty()) return {};
    int n = WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), nullptr, 0, nullptr, nullptr);
    std::string s(n, '\0');
    WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), s.data(), n, nullptr, nullptr);
    return s;
}
static std::wstring FromUtf8(const std::string& s) {
    if (s.empty()) return {};
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
    std::wstring w(n, L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), w.data(), n);
    return w;
}
static CRITICAL_SECTION g_logCs;  // Log is called from loader threads too
static void Log(const std::wstring& msg) {
    EnterCriticalSection(&g_logCs);
    {
        std::ofstream f(std::filesystem::path(g.dir + L"log.txt"), std::ios::app | std::ios::binary);
        f << ToUtf8(msg) << "\n";
    }
    LeaveCriticalSection(&g_logCs);
}

// RAII wrappers over engine-owned objects (ttstr is one pointer; tTJSVariant fits in 32 bytes).
struct TStr {
    void* p = nullptr;
    explicit TStr(const std::wstring& s) { g.strCtor(this, s.c_str()); }
    ~TStr() { g.strDtor(this); }
    TStr(const TStr&) = delete;
    TStr& operator=(const TStr&) = delete;
};
struct TVar {
    alignas(8) unsigned char buf[32] = {};
    TVar() { g.varCtor(buf); }
    ~TVar() { g.varDtor(buf); }
    TVar(const TVar&) = delete;
    TVar& operator=(const TVar&) = delete;
};
// tTJSVariantString: {int RefCount; wchar_t* LongString; wchar_t ShortString[...]; ...}
static std::wstring VsToW(void* vs) {
    if (!vs) return {};
    auto b = static_cast<unsigned char*>(vs);
    auto lp = *reinterpret_cast<wchar_t**>(b + 4);
    return lp ? lp : reinterpret_cast<wchar_t*>(b + 8);
}
static std::wstring Esc(const std::wstring& s) {
    std::wstring r;
    for (wchar_t c : s) {
        if (c == L'\\' || c == L'"') r += L'\\';
        r += c;
    }
    return r;
}
// Evaluates a TJS function body; TJS exceptions are turned into "!ERR:" strings.
static std::wstring EvalBody(const std::wstring& body) {
    std::wstring expr = L"(function(){try{" + body + L"}catch(e){return \"!ERR:\"+e.message;}})()";
    TStr e(expr);
    TVar v;
    g.execExpr(&e, v.buf);
    return VsToW(g.varAsStr(v.buf));  // callers make the body return a string
}
static std::wstring EvalExpr(const std::wstring& expr) { return EvalBody(L"return \"\"+(" + expr + L");"); }

static std::wstring OutPathFor(const std::wstring& placed) {
    std::wstring arc = L"local", inner = placed;
    if (auto gt = placed.find(L'>'); gt != std::wstring::npos) {
        std::wstring a = placed.substr(0, gt);
        arc = a.substr(a.find_last_of(L"/\\") + 1);
        inner = placed.substr(gt + 1);
    } else if (auto ps = placed.find(L"://./"); ps != std::wstring::npos) {
        arc = placed.substr(0, ps);  // e.g. "arc" for arc://./system/Initialize.tjs
        inner = placed.substr(ps + 5);
    } else {
        inner = placed.substr(placed.find_last_of(L"/\\") + 1);
    }
    for (auto& c : inner)
        if (c == L':' || c == L'*' || c == L'?' || c == L'"' || c == L'<' || c == L'>' || c == L'|') c = L'_';
    return g.dir + L"out\\" + arc + L"\\" + inner;
}

static std::wstring DumpOne(const std::wstring& name) {
    std::wstring placed = name;
    if (name.find(L'>') == std::wstring::npos && name.rfind(L"file:", 0) != 0) {
        placed = EvalExpr(L"Storages.getPlacedPath(\"" + Esc(name) + L"\")");
        if (placed.empty()) return L"MISS\t" + name;
        if (placed.rfind(L"!ERR:", 0) == 0) return L"ERR\t" + name + L"\t" + placed;
    }
    TStr pn(placed);
    IStream* st = g.createIStream(&pn, 0);
    if (!st) return L"NOSTREAM\t" + name + L"\t" + placed;
    std::vector<char> data;
    char buf[65536];
    ULONG got = 0;
    while (SUCCEEDED(st->Read(buf, sizeof buf, &got)) && got) data.insert(data.end(), buf, buf + got);
    st->Release();
    std::filesystem::path out = OutPathFor(placed);
    std::filesystem::create_directories(out.parent_path());
    std::ofstream(out, std::ios::binary).write(data.data(), data.size());
    return L"OK\t" + name + L"\t" + placed + L"\t" + std::to_wstring(data.size());
}

// "#stub <signature>": address of an exporter function + first bytes; "#mem <hexaddr> <len>": hex dump.
static std::wstring HexDump(const unsigned char* p, size_t n) {
    std::wstring r;
    wchar_t b[4];
    for (size_t i = 0; i < n; ++i) {
        swprintf(b, 4, L"%02x", p[i]);
        r += b;
    }
    return r;
}
static std::wstring DebugCmd(const std::wstring& line) {
    if (line.rfind(L"#stub ", 0) == 0) {
        std::string sig(line.begin() + 6, line.end());
        const char* n = sig.c_str();
        void* fn = nullptr;
        g.exporter->QueryFunctionsByNarrowString(&n, &fn, 1);
        if (!fn) return L"STUB\tnot found";
        wchar_t a[16];
        swprintf(a, 16, L"%08x", (unsigned)(uintptr_t)fn);
        return std::wstring(L"STUB\t") + a + L"\t" + HexDump(static_cast<unsigned char*>(fn), 64);
    }
    unsigned addr = 0, len = 0;
    if (swscanf(line.c_str(), L"#mem %x %u", &addr, &len) == 2 && len <= 4096)
        return L"MEM\t" + HexDump(reinterpret_cast<unsigned char*>((uintptr_t)addr), len);
    return L"BADCMD";
}

static void RunBatch() {
    std::ifstream in(std::filesystem::path(g.dir + L"names.txt"), std::ios::binary);
    std::string all((std::istreambuf_iterator<char>(in)), {});
    in.close();
    std::wstring w = FromUtf8(all);
    std::string out;
    size_t pos = 0;
    while (pos <= w.size()) {
        size_t nl = w.find(L'\n', pos);
        std::wstring line = w.substr(pos, nl == std::wstring::npos ? std::wstring::npos : nl - pos);
        pos = nl == std::wstring::npos ? w.size() + 1 : nl + 1;
        while (!line.empty() && (line.back() == L'\r' || line.back() == L' ')) line.pop_back();
        if (!line.empty() && line[0] == 0xFEFF) line.erase(0, 1);
        if (line.empty()) continue;
        std::wstring r;
        try {
            if (line[0] == L'#') r = DebugCmd(line);
            else if (line[0] == L'!') r = L"EXPR\t" + EvalExpr(line.substr(1));
            else if (line[0] == L'@') r = L"EXPR\t" + EvalBody(line.substr(1));
            else r = DumpOne(line);
        } catch (...) {
            r = L"EXC\t" + line;
        }
        out += ToUtf8(r) + "\n";
    }
    std::ofstream(std::filesystem::path(g.dir + L"result.txt"), std::ios::binary) << out;
    std::ofstream(std::filesystem::path(g.dir + L"done"), std::ios::binary) << "1";
}

// ---------------- patch redirection ----------------
// Persistent engine strings for the patch paths, created on the main thread once the exporter is
// known, so the hook (which may run on loader threads) never allocates TJS objects.
static std::unordered_map<std::wstring, TStr*> g_patchNames;
static std::unordered_set<std::wstring> g_loggedPatch;
extern "C" void* g_tvpCreateStreamTramp = nullptr;

static const void* __stdcall RedirectStreamName(const void* name, unsigned flags) {
    if (flags != 0) return name;  // reads only (TJS_BS_READ)
    std::wstring n = VsToW(*static_cast<void* const*>(name));
    if (n.find(L"/_tl/patch/") != std::wstring::npos) return name;
    size_t cut = n.find_last_of(L"/\\>");
    std::wstring base = cut == std::wstring::npos ? n : n.substr(cut + 1);
    CharLowerBuffW(base.data(), (DWORD)base.size());
    auto it = g_patchNames.find(base);
    if (it == g_patchNames.end()) return name;
    EnterCriticalSection(&g_logCs);
    bool first = g_loggedPatch.insert(base).second;
    LeaveCriticalSection(&g_logCs);
    if (first) Log(L"patched: " + n);
    return it->second;
}

// Entry: ecx = const ttstr& name, edx = flags (MSVC fastcall-style internal function).
extern "C" __declspec(naked) void HookTVPCreateStream() {
    __asm {
        push ecx
        push edx
        push edx
        push ecx
        call RedirectStreamName
        pop edx
        pop ecx
        mov ecx, eax
        jmp dword ptr [g_tvpCreateStreamTramp]
    }
}

// Finds TVPCreateStream through the exported TVPCreateIStream stub and patches its 5-byte prologue.
// Every step checks the exact bytes seen in this build, so a different exe is left untouched.
static bool InstallCreateStreamHook() {
    auto stub = static_cast<unsigned char*>(g.fn[6]);  // IStream * ::TVPCreateIStream stub
    static const unsigned char kStub[] = {0x55, 0x8b, 0xec, 0x8b, 0x55, 0x0c, 0x8b, 0x4d, 0x08, 0xe8};
    if (std::memcmp(stub, kStub, sizeof kStub)) return false;
    unsigned char* ci = stub + 14 + *reinterpret_cast<int*>(stub + 10);
    static const unsigned char kPre[] = {0xc7, 0x45, 0xfc, 0, 0, 0, 0, 0xe8};  // mov [ebp-4],0; call
    unsigned char* call = nullptr;
    for (int i = 0; i < 96 && !call; ++i)
        if (!std::memcmp(ci + i, kPre, sizeof kPre)) call = ci + i + 7;
    if (!call) return false;
    unsigned char* target = call + 5 + *reinterpret_cast<int*>(call + 1);
    static const unsigned char kProlog[] = {0x55, 0x8b, 0xec, 0x6a, 0xff};  // push ebp; mov ebp,esp; push -1
    if (std::memcmp(target, kProlog, sizeof kProlog)) return false;

    auto tramp = static_cast<unsigned char*>(
        VirtualAlloc(nullptr, 16, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE));
    if (!tramp) return false;
    std::memcpy(tramp, kProlog, 5);
    tramp[5] = 0xe9;
    *reinterpret_cast<int*>(tramp + 6) = static_cast<int>(target + 5 - (tramp + 10));
    g_tvpCreateStreamTramp = tramp;

    DWORD old;
    VirtualProtect(target, 5, PAGE_EXECUTE_READWRITE, &old);
    target[0] = 0xe9;
    *reinterpret_cast<int*>(target + 1) =
        static_cast<int>(reinterpret_cast<unsigned char*>(&HookTVPCreateStream) - (target + 5));
    VirtualProtect(target, 5, old, &old);
    FlushInstructionCache(GetCurrentProcess(), target, 5);
    return true;
}

static void LoadPatchList(const std::wstring& gameDir) {
    std::wstring dir = gameDir + L"_tl\\patch\\";
    std::wstring krDir = L"file://./";
    krDir += static_cast<wchar_t>(towlower(gameDir[0]));
    for (size_t i = 2; i < gameDir.size(); ++i) krDir += gameDir[i] == L'\\' ? L'/' : gameDir[i];
    krDir += L"_tl/patch/";
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW((dir + L"*").c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE) return;
    do {
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        std::wstring key = fd.cFileName;
        CharLowerBuffW(key.data(), (DWORD)key.size());
        g.patch[key] = krDir + fd.cFileName;
    } while (FindNextFileW(h, &fd));
    FindClose(h);
}

// ---------------- hooks ----------------
static HRESULT __stdcall MyV2Link(iTVPFunctionExporter* e) {
    V2LinkFn orig = g.pendingV2Link;
    g.pendingV2Link = nullptr;
    if (!g.exporter) {
        g.exporter = e;
        g.mainTid = GetCurrentThreadId();
        g.ready = e->QueryFunctionsByNarrowString(kFuncNames, g.fn, 7);
        Log(L"exporter captured, functions " + std::wstring(g.ready ? L"OK" : L"MISSING"));
        if (g.ready && !g.patch.empty()) {
            for (auto& [key, path] : g.patch) g_patchNames[key] = new TStr(path);  // lives forever
            Log(L"TVPCreateStream hook " + std::wstring(InstallCreateStreamHook() ? L"installed" : L"FAILED"));
        }
    }
    return orig(e);
}

static FARPROC WINAPI HookGetProcAddress(HMODULE h, LPCSTR name) {
    FARPROC r = g.origGPA(h, name);
    if (r && (reinterpret_cast<ULONG_PTR>(name) >> 16) &&
        std::strcmp(name, "V2Link") == 0) {
        g.pendingV2Link = reinterpret_cast<V2LinkFn>(r);
        return reinterpret_cast<FARPROC>(&MyV2Link);
    }
    return r;
}

// Runs _tl\init.tjs once, as soon as the game's default.tjs has defined SetupMessageTextRegion.
static void TryRunInit() {
    DWORD t = GetTickCount();
    if (t - g.lastInitPoll < 50) return;
    g.lastInitPoll = t;
    try {
        if (EvalExpr(L"typeof global.SetupMessageTextRegion") != L"Object") return;
        g.initDone = true;
        Log(L"init.tjs: " + EvalBody(L"Scripts.execStorage(System.exePath + \"_tl/init.tjs\"); return \"ok\";"));
    } catch (...) {
        g.initDone = true;
        Log(L"init.tjs threw");
    }
}

static BOOL WINAPI HookPeekMessageW(LPMSG m, HWND h, UINT a, UINT b, UINT rm) {
    if (!g.initDone && !g.patch.empty() && g.ready && !g.busy && GetCurrentThreadId() == g.mainTid) {
        g.busy = true;
        TryRunInit();
        g.busy = false;
    }
    if (g.dumpOn && g.ready && !g.busy && GetCurrentThreadId() == g.mainTid) {
        DWORD t = GetTickCount();
        if (t - g.lastPoll > 300) {
            g.lastPoll = t;
            std::wstring go = g.dir + L"go";
            if (GetFileAttributesW(go.c_str()) != INVALID_FILE_ATTRIBUTES) {
                g.busy = true;
                DeleteFileW(go.c_str());
                try {
                    RunBatch();
                } catch (...) {
                    Log(L"RunBatch threw");
                }
                g.busy = false;
            }
        }
    }
    return g.origPeek(m, h, a, b, rm);
}

// Patches every IAT slot of the exe that currently points at `target`.
static void* HookIAT(void* target, void* hook) {
    auto base = reinterpret_cast<BYTE*>(GetModuleHandleW(nullptr));
    auto nt = reinterpret_cast<IMAGE_NT_HEADERS*>(base + reinterpret_cast<IMAGE_DOS_HEADER*>(base)->e_lfanew);
    auto& dir = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    void* orig = nullptr;
    for (auto imp = reinterpret_cast<IMAGE_IMPORT_DESCRIPTOR*>(base + dir.VirtualAddress); imp->Name; ++imp) {
        for (auto ft = reinterpret_cast<IMAGE_THUNK_DATA*>(base + imp->FirstThunk); ft->u1.Function; ++ft) {
            if (reinterpret_cast<void*>(ft->u1.Function) != target) continue;
            DWORD old;
            VirtualProtect(&ft->u1.Function, sizeof(void*), PAGE_READWRITE, &old);
            orig = reinterpret_cast<void*>(ft->u1.Function);
            ft->u1.Function = reinterpret_cast<ULONG_PTR>(hook);
            VirtualProtect(&ft->u1.Function, sizeof(void*), old, &old);
        }
    }
    return orig;
}

BOOL WINAPI DllMain(HINSTANCE inst, DWORD reason, LPVOID) {
    if (reason != DLL_PROCESS_ATTACH) return TRUE;
    DisableThreadLibraryCalls(inst);
    InitializeCriticalSection(&g_logCs);

    wchar_t sys[MAX_PATH];
    GetSystemDirectoryW(sys, MAX_PATH);
    HMODULE real = LoadLibraryW((std::wstring(sys) + L"\\version.dll").c_str());
    for (int i = 0; i < 17; ++i) g_ver[i] = real ? GetProcAddress(real, kVerNames[i]) : nullptr;

    wchar_t exe[MAX_PATH];
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring d = exe;
    std::wstring gameDir = d.substr(0, d.find_last_of(L'\\') + 1);
    g.dir = gameDir + L"_tl\\dump\\";
    g.dumpOn = GetFileAttributesW(g.dir.c_str()) != INVALID_FILE_ATTRIBUTES;
    LoadPatchList(gameDir);
    if (!g.dumpOn) g.dir = gameDir + L"_tl\\";  // log location
    if (!g.dumpOn && g.patch.empty()) return TRUE;  // nothing to do: plain proxy
    // PeekMessageW drives both the dumper and the one-shot init script.

    HMODULE k32 = GetModuleHandleW(L"kernel32.dll");
    HMODULE u32 = LoadLibraryW(L"user32.dll");
    g.origGPA = reinterpret_cast<decltype(g.origGPA)>(
        HookIAT(reinterpret_cast<void*>(GetProcAddress(k32, "GetProcAddress")), &HookGetProcAddress));
    g.origPeek = reinterpret_cast<decltype(g.origPeek)>(
        HookIAT(reinterpret_cast<void*>(GetProcAddress(u32, "PeekMessageW")), &HookPeekMessageW));
    Log(L"krhook loaded; patch files " + std::to_wstring(g.patch.size()) + L"; GetProcAddress hook " + std::wstring(g.origGPA ? L"ok" : L"FAIL") +
        L", PeekMessageW hook " + std::wstring(g.origPeek ? L"ok" : L"FAIL"));
    return TRUE;
}
