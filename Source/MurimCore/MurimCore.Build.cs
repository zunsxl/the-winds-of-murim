using UnrealBuildTool;

public class MurimCore : ModuleRules
{
	public MurimCore(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		bWarningsAsErrors = true;

		PublicDependencyModuleNames.AddRange(new string[] { "Core" });
	}
}
