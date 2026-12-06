// iuh-driverctl: small native helper for Apple USB devices on Windows.
//
//   iuh-driverctl list [--all]                          JSON array of present Apple (or all) USB device nodes (read-only)
//   iuh-driverctl watch [--seconds N]                   JSON lines for Apple USB arrivals/removals (read-only)
//   iuh-driverctl install --instance <id> --inf <path>  bind the driver in <path> to ONE device instance (admin)
//   iuh-driverctl rollback --instance <id>              roll that instance back to its previous driver (admin)
//
// Why native: UpdateDriverForPlugAndPlayDevices(INSTALLFLAG_FORCE) updates every present device that
// matches a hardware ID. DiInstallDevice targets exactly one device instance, which is what a
// recovery-mode helper needs. CM_Register_Notification replaces polling.
//
// Safety: install/rollback only accept the composite device node of an Apple device in Recovery
// Mode (USB\VID_05AC&PID_1281\...). Interfaces (MI_xx) and every other device are refused.
//
// SPDX-License-Identifier: GPL-3.0-or-later

#define WIN32_LEAN_AND_MEAN
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>
#include <initguid.h>  // must precede devpkey.h / usbiodef.h so the keys and GUIDs are defined here
#include <cfgmgr32.h>
#include <devpkey.h>
#include <newdev.h>
#include <setupapi.h>
#include <usbiodef.h>

#include <atomic>
#include <cstdio>
#include <string>
#include <vector>

#pragma comment(lib, "setupapi.lib")
#pragma comment(lib, "cfgmgr32.lib")
#pragma comment(lib, "newdev.lib")

namespace {

constexpr wchar_t kAppleUsbPrefix[] = L"USB\\VID_05AC&";
constexpr wchar_t kRecoveryPrefix[] = L"USB\\VID_05AC&PID_1281\\";

std::string to_utf8(const std::wstring& w) {
    if (w.empty()) return {};
    int n = WideCharToMultiByte(CP_UTF8, 0, w.c_str(), static_cast<int>(w.size()), nullptr, 0, nullptr, nullptr);
    std::string s(n, '\0');
    WideCharToMultiByte(CP_UTF8, 0, w.c_str(), static_cast<int>(w.size()), s.data(), n, nullptr, nullptr);
    return s;
}

std::string json_str(const std::wstring& w) {
    std::string in = to_utf8(w), out = "\"";
    for (char c : in) {
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (static_cast<unsigned char>(c) < 0x20) { char b[8]; snprintf(b, sizeof b, "\\u%04x", c); out += b; }
                else out += c;
        }
    }
    return out + "\"";
}

bool starts_with_ci(const std::wstring& s, const wchar_t* prefix) {
    size_t n = wcslen(prefix);
    return s.size() >= n && _wcsnicmp(s.c_str(), prefix, n) == 0;
}

bool is_recovery_parent(const std::wstring& id) {
    return starts_with_ci(id, kRecoveryPrefix) && id.find(L"&MI_") == std::wstring::npos;
}

std::wstring dev_prop_string(HDEVINFO set, SP_DEVINFO_DATA& dev, const DEVPROPKEY& key) {
    DEVPROPTYPE type = 0;
    DWORD size = 0;
    SetupDiGetDevicePropertyW(set, &dev, &key, &type, nullptr, 0, &size, 0);
    if (size == 0) return {};
    std::vector<BYTE> buf(size);
    if (!SetupDiGetDevicePropertyW(set, &dev, &key, &type, buf.data(), size, nullptr, 0)) return {};
    if (type == DEVPROP_TYPE_STRING) return reinterpret_cast<wchar_t*>(buf.data());
    if (type == DEVPROP_TYPE_STRING_LIST) return reinterpret_cast<wchar_t*>(buf.data());  // first entry
    return {};
}

int cmd_list(bool all) {
    HDEVINFO set = SetupDiGetClassDevsW(nullptr, L"USB", nullptr, DIGCF_ALLCLASSES | DIGCF_PRESENT);
    if (set == INVALID_HANDLE_VALUE) { fprintf(stderr, "SetupDiGetClassDevs failed: %lu\n", GetLastError()); return 1; }
    printf("[");
    bool first = true;
    SP_DEVINFO_DATA dev{sizeof(dev)};
    for (DWORD i = 0; SetupDiEnumDeviceInfo(set, i, &dev); ++i) {
        wchar_t id[MAX_DEVICE_ID_LEN];
        if (CM_Get_Device_IDW(dev.DevInst, id, MAX_DEVICE_ID_LEN, 0) != CR_SUCCESS) continue;
        std::wstring iid(id);
        if (!all && !starts_with_ci(iid, kAppleUsbPrefix)) continue;
        ULONG status = 0, problem = 0;
        CM_Get_DevNode_Status(&status, &problem, dev.DevInst, 0);
        printf("%s{\"InstanceId\":%s,\"Service\":%s,\"FriendlyName\":%s,\"DriverInf\":%s,\"Status\":\"%s\",\"Problem\":%lu}",
               first ? "" : ",", json_str(iid).c_str(),
               json_str(dev_prop_string(set, dev, DEVPKEY_Device_Service)).c_str(),
               json_str(dev_prop_string(set, dev, DEVPKEY_NAME)).c_str(),
               json_str(dev_prop_string(set, dev, DEVPKEY_Device_DriverInfPath)).c_str(),
               problem ? "Error" : "OK", problem);
        first = false;
    }
    printf("]\n");
    SetupDiDestroyDeviceInfoList(set);
    return 0;
}

std::atomic<bool> g_stop{false};

DWORD CALLBACK on_notify(HCMNOTIFICATION, PVOID, CM_NOTIFY_ACTION action, PCM_NOTIFY_EVENT_DATA data, DWORD) {
    if (action != CM_NOTIFY_ACTION_DEVICEINTERFACEARRIVAL && action != CM_NOTIFY_ACTION_DEVICEINTERFACEREMOVAL)
        return ERROR_SUCCESS;
    const wchar_t* link = data->u.DeviceInterface.SymbolicLink;
    std::wstring instance;
    DEVPROPTYPE type;
    wchar_t buf[MAX_DEVICE_ID_LEN] = {};
    ULONG size = sizeof(buf);
    if (CM_Get_Device_Interface_PropertyW(link, &DEVPKEY_Device_InstanceId, &type, reinterpret_cast<PBYTE>(buf),
                                          &size, 0) == CR_SUCCESS)
        instance = buf;
    if (instance.empty() || !starts_with_ci(instance, kAppleUsbPrefix)) return ERROR_SUCCESS;
    printf("{\"event\":\"%s\",\"InstanceId\":%s,\"time\":%llu}\n",
           action == CM_NOTIFY_ACTION_DEVICEINTERFACEARRIVAL ? "arrival" : "removal", json_str(instance).c_str(),
           static_cast<unsigned long long>(GetTickCount64()));
    fflush(stdout);
    return ERROR_SUCCESS;
}

BOOL WINAPI on_ctrl(DWORD) { g_stop = true; return TRUE; }

int cmd_watch(DWORD seconds) {
    CM_NOTIFY_FILTER filter{};
    filter.cbSize = sizeof(filter);
    filter.FilterType = CM_NOTIFY_FILTER_TYPE_DEVICEINTERFACE;
    filter.u.DeviceInterface.ClassGuid = GUID_DEVINTERFACE_USB_DEVICE;
    HCMNOTIFICATION handle = nullptr;
    CONFIGRET cr = CM_Register_Notification(&filter, nullptr, on_notify, &handle);
    if (cr != CR_SUCCESS) { fprintf(stderr, "CM_Register_Notification failed: %lu\n", cr); return 1; }
    SetConsoleCtrlHandler(on_ctrl, TRUE);
    printf("{\"event\":\"ready\"}\n");
    fflush(stdout);
    ULONGLONG end = seconds ? GetTickCount64() + seconds * 1000ULL : 0;
    while (!g_stop && (!end || GetTickCount64() < end)) Sleep(200);
    CM_Unregister_Notification(handle);
    return 0;
}

bool open_instance(HDEVINFO& set, SP_DEVINFO_DATA& dev, const std::wstring& instance) {
    set = SetupDiCreateDeviceInfoList(nullptr, nullptr);
    if (set == INVALID_HANDLE_VALUE) return false;
    dev.cbSize = sizeof(dev);
    return SetupDiOpenDeviceInfoW(set, instance.c_str(), nullptr, 0, &dev) != FALSE;
}

int cmd_install(const std::wstring& instance, const std::wstring& inf) {
    if (!is_recovery_parent(instance)) {
        fprintf(stderr, "Refused: only the Recovery Mode composite device (USB\\VID_05AC&PID_1281\\...) is accepted.\n");
        return 3;
    }
    HDEVINFO set;
    SP_DEVINFO_DATA dev;
    if (!open_instance(set, dev, instance)) { fprintf(stderr, "Device instance not found: %lu\n", GetLastError()); return 4; }

    SP_DEVINSTALL_PARAMS_W params{sizeof(params)};
    SetupDiGetDeviceInstallParamsW(set, &dev, &params);
    params.Flags |= DI_ENUMSINGLEINF;
    params.FlagsEx |= DI_FLAGSEX_ALLOWEXCLUDEDDRVS;
    wcsncpy_s(params.DriverPath, inf.c_str(), _TRUNCATE);
    SetupDiSetDeviceInstallParamsW(set, &dev, &params);

    int rc = 0;
    if (!SetupDiBuildDriverInfoList(set, &dev, SPDIT_COMPATDRIVER)) {
        fprintf(stderr, "SetupDiBuildDriverInfoList failed: %lu\n", GetLastError()); rc = 5;
    } else {
        SP_DRVINFO_DATA_W drv{sizeof(drv)};
        if (!SetupDiEnumDriverInfoW(set, &dev, SPDIT_COMPATDRIVER, 0, &drv)) {
            fprintf(stderr, "The INF does not match this device: %lu\n", GetLastError()); rc = 6;
        } else if (!SetupDiSetSelectedDriverW(set, &dev, &drv)) {
            fprintf(stderr, "SetupDiSetSelectedDriver failed: %lu\n", GetLastError()); rc = 7;
        } else {
            BOOL reboot = FALSE;
            if (!DiInstallDevice(nullptr, set, &dev, &drv, DIIDFLAG_NOFINISHINSTALLUI, &reboot)) {
                fprintf(stderr, "DiInstallDevice failed: %lu\n", GetLastError()); rc = 8;
            } else {
                printf("{\"installed\":true,\"driver\":%s,\"reboot\":%s}\n", json_str(drv.Description).c_str(),
                       reboot ? "true" : "false");
            }
        }
        SetupDiDestroyDriverInfoList(set, &dev, SPDIT_COMPATDRIVER);
    }
    SetupDiDestroyDeviceInfoList(set);
    return rc;
}

int cmd_rollback(const std::wstring& instance) {
    if (!is_recovery_parent(instance)) { fprintf(stderr, "Refused: not a Recovery Mode composite device.\n"); return 3; }
    HDEVINFO set;
    SP_DEVINFO_DATA dev;
    if (!open_instance(set, dev, instance)) { fprintf(stderr, "Device instance not found: %lu\n", GetLastError()); return 4; }
    BOOL reboot = FALSE;
    BOOL ok = DiRollbackDriver(set, &dev, nullptr, ROLLBACK_FLAG_NO_UI, &reboot);
    DWORD err = GetLastError();
    SetupDiDestroyDeviceInfoList(set);
    if (!ok) { fprintf(stderr, "DiRollbackDriver failed: %lu\n", err); return 9; }
    printf("{\"rolled_back\":true,\"reboot\":%s}\n", reboot ? "true" : "false");
    return 0;
}

std::wstring arg_value(int argc, wchar_t** argv, const wchar_t* name) {
    for (int i = 2; i + 1 < argc; ++i)
        if (_wcsicmp(argv[i], name) == 0) return argv[i + 1];
    return {};
}

}  // namespace

int wmain(int argc, wchar_t** argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: iuh-driverctl list | watch [--seconds N] | install --instance ID --inf PATH | rollback --instance ID\n");
        return 2;
    }
    std::wstring cmd = argv[1];
    if (cmd == L"list") return cmd_list(argc > 2 && _wcsicmp(argv[2], L"--all") == 0);
    if (cmd == L"watch") {
        std::wstring s = arg_value(argc, argv, L"--seconds");
        return cmd_watch(s.empty() ? 0 : static_cast<DWORD>(_wtoi(s.c_str())));
    }
    if (cmd == L"install") return cmd_install(arg_value(argc, argv, L"--instance"), arg_value(argc, argv, L"--inf"));
    if (cmd == L"rollback") return cmd_rollback(arg_value(argc, argv, L"--instance"));
    fprintf(stderr, "unknown command\n");
    return 2;
}
