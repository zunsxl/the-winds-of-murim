using System;
using UnrealBuildTool;
using System.Collections.Generic;

public class TheWindsOfMurimEditorTarget : TargetRules
{
    public TheWindsOfMurimEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        CppStandard = CppStandardVersion.Cpp20;
        bWarningsAsErrors = true;
        bOverrideBuildEnvironment = true;
        bUseAdaptiveUnityBuild = false;

        if (Target.Platform == UnrealTargetPlatform.Win64)
        {
            // MSVC 14.52 emits C4864 in UE 5.8's Core/Public/Misc/Attribute.h; suppress only C4864 while keeping bWarningsAsErrors = true.
            AdditionalCompilerArguments = "/wd4864";
            WindowsPlatform.bWriteSarif = false;
            bDisableDebugInfoForGeneratedCode = true;

            if (!bCodeCoverage && Environment.GetEnvironmentVariable("TWOM_EDITOR_DEBUG_INFO") != "1")
            {
                DebugInfo = DebugInfoMode.None;
                WindowsPlatform.bNoLinkerDebugInfo = true;
            }
            else if (!WindowsPlatform.Compiler.IsClang())
            {
                bUseIncrementalLinking = true;
            }

            if (WindowsPlatform.Compiler.IsClang())
            {
                if (bCodeCoverage)
                {
                    // Enable continuous profile counter sync (%c) so coverage persists even when UE exits via TerminateProcess.
                    AdditionalCompilerArguments += " /clang:-mllvm /clang:-runtime-counter-relocation";
                }
                // Launcher UE 5.8 Core is built with MSVC (extern "C" Win32 imports), while Clang compiles
                // MinimalWindowsApi.h with C++-mangled Windows:: imports. Map those inline Win32 helpers to kernel32.
                AdditionalLinkerArguments += " " + string.Join(" ", new string[]
                {
                    "/ALTERNATENAME:__imp_?DeleteCriticalSection@Windows@@YAXPEAU_RTL_CRITICAL_SECTION@@@Z=__imp_DeleteCriticalSection",
                    "/ALTERNATENAME:__imp_?EnterCriticalSection@Windows@@YAXPEAU_RTL_CRITICAL_SECTION@@@Z=__imp_EnterCriticalSection",
                    "/ALTERNATENAME:__imp_?FlsGetValue@Windows@@YAPEAXK@Z=__imp_FlsGetValue",
                    "/ALTERNATENAME:__imp_?FlsSetValue@Windows@@YAHKPEAX@Z=__imp_FlsSetValue",
                    "/ALTERNATENAME:__imp_?GetCurrentThreadId@Windows@@YAKXZ=__imp_GetCurrentThreadId",
                    "/ALTERNATENAME:__imp_?InitializeCriticalSectionAndSpinCount@Windows@@YAHPEAU_RTL_CRITICAL_SECTION@@K@Z=__imp_InitializeCriticalSectionAndSpinCount",
                    "/ALTERNATENAME:__imp_?LeaveCriticalSection@Windows@@YAXPEAU_RTL_CRITICAL_SECTION@@@Z=__imp_LeaveCriticalSection",
                    "/ALTERNATENAME:__imp_?QueryPerformanceCounter@Windows@@YAHPEAT_LARGE_INTEGER@@@Z=__imp_QueryPerformanceCounter",
                    "/ALTERNATENAME:__imp_?QueryPerformanceFrequency@Windows@@YAHPEAT_LARGE_INTEGER@@@Z=__imp_QueryPerformanceFrequency"
                });
            }
        }

        ExtraModuleNames.AddRange(new string[] { "MurimCore", "MurimGame", "MurimEditor", "MurimGameTests" });
    }
}
