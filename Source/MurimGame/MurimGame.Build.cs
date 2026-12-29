using UnrealBuildTool;

public class MurimGame : ModuleRules
{
    public MurimGame(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivatePCHHeaderFile = "Private/MurimGamePrivatePCH.h";
        bUseUnity = true;
        MinSourceFilesForUnityBuildOverride = 1;
        NumIncludedBytesPerUnityCPPOverride = 80 * 1024;
        CppStandard = CppStandardVersion.Cpp20;
        bWarningsAsErrors = true;

        PublicDependencyModuleNames.AddRange(
            new string[]
            {
                "Core",
                "CoreUObject",
                "Engine",
                "InputCore",
                "EnhancedInput",
                "Slate",
                "SlateCore",
                "UMG",
                "Niagara",
                "MurimCore"
            }
        );

        PrivateDependencyModuleNames.AddRange(
            new string[]
            {
                "Json",
                "JsonUtilities",
                "ApplicationCore",
                "RenderCore",
                "RHI"
            }
        );
    }
}
