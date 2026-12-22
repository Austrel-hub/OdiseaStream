#define UNICODE
#define _UNICODE
#include <windows.h>
#include <wchar.h>

// El intérprete privado y el guion se resuelven desde el ejecutable.
int WINAPI wWinMain(HINSTANCE h,HINSTANCE prev,PWSTR args,int show) {
    wchar_t dir[32768], python[32768], cmd[32768];
    DWORD n = GetModuleFileNameW(NULL,dir,32768);
    if(!n || n>=32768 || !wcsrchr(dir,L'\\')) return 1;
    *wcsrchr(dir,L'\\')=0;
    STARTUPINFOW si={sizeof(si)};
    PROCESS_INFORMATION pi={0};
    if(swprintf_s(python,32768,L"%s\\runtime\\pythonw.exe",dir)<0 ||
       swprintf_s(cmd,32768,L"\"%s\" -I -B -X utf8 \"%s\\OdiseaStream.py\"",python,dir)<0 ||
       !CreateProcessW(python,cmd,NULL,NULL,FALSE,0,NULL,dir,&si,&pi)) {
        MessageBoxW(NULL,L"No se pudo iniciar el programa. Reinstala el paquete de Windows.",L"OdiseaStream",MB_ICONERROR);
        return 1;
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
