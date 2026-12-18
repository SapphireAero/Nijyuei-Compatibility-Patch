#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <mmdeviceapi.h>
#include <audiopolicy.h>
#include <wchar.h>

// Index 0 is the CD-replacement BGM player; index 1 is the game audio.
static volatile LONG wanted[2] = {-1, -1};
static wchar_t config[MAX_PATH], player[MAX_PATH];
static const wchar_t* keys[] = {L"BGM", L"SE"};
static constexpr int ids[] = {1011, 1028};
static bool started;

static int lane(DWORD pid) {
    if (pid == GetCurrentProcessId()) return 1;
    if (!*player || !pid) return -1;
    HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (!process) return -1;
    wchar_t name[MAX_PATH];
    DWORD size = ARRAYSIZE(name);
    bool match = QueryFullProcessImageNameW(process, 0, name, &size) &&
                 _wcsicmp(name, player) == 0;
    CloseHandle(process);
    return match ? 0 : -1;
}

// In this version of _inmm, the CD replacement sends per-game volume
// messages to _inmmserv. Reuse that connection instead of trying to set a
// nonexistent analog CD source or changing the helper's entire audio session.
static bool inmm_message(UINT message, LPARAM param, DWORD_PTR* result) {
    auto base = reinterpret_cast<BYTE*>(GetModuleHandleW(L"_inmm.dll"));
    if (!base) return false;
    auto aux = reinterpret_cast<BYTE*>(GetProcAddress(reinterpret_cast<HMODULE>(base),"_uxSetVolume"));
    if (aux != base+0xcbb0 ||
        aux[0x16] != 0xa0 || *reinterpret_cast<DWORD*>(aux+0x17) !=
            reinterpret_cast<DWORD>(base+0x24868) ||
        !*reinterpret_cast<volatile BYTE*>(base+0x24868)) return false;
    auto connection = *reinterpret_cast<volatile DWORD**>(base+0x2486c);
    if (!connection || !connection[0]) return false;
    HWND server = reinterpret_cast<HWND>(connection[0]);
    DWORD pid = 0;
    GetWindowThreadProcessId(server,&pid);
    if (lane(pid) != 0) return false;
    return SendMessageTimeoutW(server,message,connection[1],param,
                               SMTO_ABORTIFHUNG | SMTO_BLOCK,150,result) != 0;
}

static LONG inmm_volume() {
    DWORD_PTR packed = 0;
    if (!inmm_message(WM_USER+9,0,&packed)) return -1;
    return (LOWORD(packed)+HIWORD(packed))/2;
}

static void apply_bgm() {
    LONG requested = InterlockedCompareExchange(&wanted[0],0,0);
    if (requested < 0) return;
    LONG actual = inmm_volume();
    if (actual >= 0 && (actual-requested > 400 || requested-actual > 400)) {
        DWORD stereo = MAKELONG(requested,requested);
        DWORD_PTR unused;
        inmm_message(WM_USER+10,static_cast<LPARAM>(stereo),&unused);
    }
}

static void apply(IMMDeviceEnumerator* devices) {
    IMMDeviceCollection* list = nullptr;
    if (FAILED(devices->EnumAudioEndpoints(eRender, DEVICE_STATE_ACTIVE, &list))) return;
    UINT count = 0;
    list->GetCount(&count);
    for (UINT i=0; i<count; ++i) {
        IMMDevice* device = nullptr;
        if (FAILED(list->Item(i, &device))) continue;
        IAudioSessionManager2* manager = nullptr;
        HRESULT status = device->Activate(__uuidof(IAudioSessionManager2), CLSCTX_ALL, nullptr,
                                          reinterpret_cast<void**>(&manager));
        device->Release();
        if (FAILED(status)) continue;
        IAudioSessionEnumerator* sessions = nullptr;
        status = manager->GetSessionEnumerator(&sessions);
        manager->Release();
        if (FAILED(status)) continue;
        int total = 0;
        sessions->GetCount(&total);
        for (int j=0; j<total; ++j) {
            IAudioSessionControl* control = nullptr;
            if (FAILED(sessions->GetSession(j, &control))) continue;
            IAudioSessionControl2* info = nullptr;
            if (SUCCEEDED(control->QueryInterface(IID_PPV_ARGS(&info)))) {
                DWORD pid = 0;
                HRESULT got = info->GetProcessId(&pid);
                int which = got == S_OK ? lane(pid) : -1;
                LONG value = which != 1 ? -1 : InterlockedCompareExchange(&wanted[1], 0, 0);
                if (value >= 0) {
                    ISimpleAudioVolume* volume = nullptr;
                    if (SUCCEEDED(info->QueryInterface(IID_PPV_ARGS(&volume)))) {
                        float actual = 0.0f, requested = value / 65535.0f;
                        if (SUCCEEDED(volume->GetMasterVolume(&actual))
                            &&
                            (actual - requested > 0.00015f || requested - actual > 0.00015f))
                            volume->SetMasterVolume(requested, nullptr);
                        volume->Release();
                    }
                }
                info->Release();
            }
            control->Release();
        }
        sessions->Release();
    }
    list->Release();
}

static DWORD WINAPI worker(void*) {
    if (FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) return 0;
    IMMDeviceEnumerator* devices = nullptr;
    for (;;) {
        apply_bgm();
        if (!devices)
            CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_INPROC_SERVER,
                             IID_PPV_ARGS(&devices));
        if (devices) apply(devices);
        Sleep(500);
    }
}

static void start_if_needed() {
    if (!started && (wanted[0] >= 0 || wanted[1] >= 0)) {
        HANDLE thread = CreateThread(nullptr, 0, worker, nullptr, 0, nullptr);
        if (thread) {
            CloseHandle(thread);
            started = true;
        }
    }
}

static BYTE* game() { return reinterpret_cast<BYTE*>(GetModuleHandleW(nullptr)); }

extern "C" int __cdecl audio_init() {
    // Keep the original read-only mixer probe for the system information tab.
    int result = reinterpret_cast<int (__cdecl*)()>(game()+0xb150)();
    wchar_t path[MAX_PATH];
    DWORD len = GetModuleFileNameW(nullptr, path, ARRAYSIZE(path));
    wchar_t* end = len && len < ARRAYSIZE(path) ? wcsrchr(path, L'\\') : nullptr;
    if (end) {
        end[1] = 0;
        if (swprintf_s(config, L"%lsnijyuei-volume.ini", path) < 0 ||
            swprintf_s(player, L"%ls_inmmserv.exe", path) < 0) config[0] = player[0] = 0;
    }
    for (int i=0; i<2 && *config; ++i) {
        UINT value = GetPrivateProfileIntW(L"volume", keys[i], 65536, config);
        if (value <= 65535) InterlockedExchange(&wanted[i], value);
    }
    start_if_needed();
    return result;
}

extern "C" int __cdecl audio_read(DWORD* out, int index) {
    if (!out || index < 0 || index > 1) return 0;
    LONG value = InterlockedCompareExchange(&wanted[index], 0, 0);
    *out = value < 0 ? 65535U : static_cast<DWORD>(value);
    return 1;
}

extern "C" INT_PTR CALLBACK audio_page(HWND window, UINT message, WPARAM wp, LPARAM lp) {
    if (message == WM_NOTIFY && lp && reinterpret_cast<NMHDR*>(lp)->code == PSN_APPLY) {
        for (int i=0; i<2; ++i) {
            HWND slider = GetDlgItem(window, ids[i]);
            if (!slider) continue;
            DWORD old;
            audio_read(&old, i);
            LONG value = static_cast<LONG>(SendMessageW(slider, TBM_GETPOS, 0, 0));
            if (value < 0 || value > 65535 || static_cast<DWORD>(value) == old) continue;
            wchar_t decimal[12];
            swprintf_s(decimal, L"%ld", value);
            if (!*config || !WritePrivateProfileStringW(L"volume", keys[i], decimal, config)) {
                MessageBoxW(window, L"无法保存音量，请确认游戏文件夹可写。", L"音量设置", MB_ICONWARNING);
                SetWindowLongPtrW(window, DWLP_MSGRESULT, PSNRET_INVALID_NOCHANGEPAGE);
                return TRUE;
            }
            InterlockedExchange(&wanted[i], value);
        }
        start_if_needed();
    }
    return reinterpret_cast<DLGPROC>(game()+0x129c0)(window, message, wp, lp);
}

// The game's own exclusive mode does not control cnc-ddraw's presentation.
// Route its two menu commands to the wrapper's documented fullscreen message.
static bool is_fullscreen(HWND window) {
    using DdIsWindowed = BOOL (__cdecl *)();
    HMODULE wrapper = GetModuleHandleW(L"ddraw.dll");
    if (wrapper) {
        FARPROC exported = GetProcAddress(wrapper,"DDIsWindowed");
        DdIsWindowed mode = nullptr;
        static_assert(sizeof(mode) == sizeof(exported));
        memcpy(&mode,&exported,sizeof(mode));
        if (mode) return !mode();
    }
    MONITORINFO monitor{sizeof(MONITORINFO)};
    RECT r{};
    return GetWindowRect(window,&r) &&
           GetMonitorInfoW(MonitorFromWindow(window,MONITOR_DEFAULTTONEAREST),&monitor) &&
           EqualRect(&monitor.rcMonitor,&r);
}

extern "C" LRESULT CALLBACK game_window(HWND window, UINT message, WPARAM wp, LPARAM lp) {
    constexpr UINT full = 40012, normal = 40013;
    if (message == WM_COMMAND && (LOWORD(wp) == full || LOWORD(wp) == normal)) {
        if ((LOWORD(wp) == full) != is_fullscreen(window))
            SendMessageW(window, WM_APP+117, 0, 0);
        return 0;
    }
    LRESULT result = reinterpret_cast<WNDPROC>(game()+0x1490)(window,message,wp,lp);
    if (message == WM_INITMENUPOPUP)
        CheckMenuRadioItem(reinterpret_cast<HMENU>(wp),full,normal,
                           is_fullscreen(window) ? full : normal, MF_BYCOMMAND);
    return result;
}
