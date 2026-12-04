using UnrealBuildTool;

public class MurimGame : ModuleRules
{
	public MurimGame(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		bWarningsAsErrors = true;

		PublicDependencyModuleNames.AddRange(
			new string[]
			{
				"Core",
				"CoreUObject",
				"Engine",
				"InputCore",
				"EnhancedInput",
				"UMG",
				"Slate",
				"SlateCore",
				"Json",
				"Niagara",
				"MurimCore"
			}
		);

		PrivateDependencyModuleNames.AddRange(
			new string[]
			{
				"Landscape",
				"RenderCore",
				"ApplicationCore"
			}
		);

		if (Target.Configuration != UnrealTargetConfiguration.Shipping)
		{
			PrivateDependencyModuleNames.AddRange(
				new string[]
				{
					"Gauntlet",
					"RHI"
				}
			);
		}
	}
}
