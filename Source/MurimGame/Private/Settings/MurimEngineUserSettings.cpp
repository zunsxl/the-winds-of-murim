#include "Settings/MurimEngineUserSettings.h"
#include "Misc/App.h"
#include "Settings/MurimUserSettings.h"

void UMurimEngineUserSettings::LoadSettings(bool bForceReload)
{
	Super::LoadSettings(bForceReload);
	// Keep version valid so UGameUserSettings::ValidateSettings() never deletes the GameUserSettings
	// branch when this subclass has not yet written its own section header.
	UpdateVersion();
	SyncSavedMurimSettings(/*bApplyGraphicsCVars=*/false);
}

void UMurimEngineUserSettings::ApplyNonResolutionSettings()
{
	UpdateVersion();
	SyncSavedMurimSettings(/*bApplyGraphicsCVars=*/false);
	Super::ApplyNonResolutionSettings();
	SyncSavedMurimSettings(/*bApplyGraphicsCVars=*/true);
}

void UMurimEngineUserSettings::SyncSavedMurimSettings(bool bApplyGraphicsCVars)
{
	if (GIsEditor || IsRunningCommandlet() || GIsAutomationTesting || !FApp::CanEverRender())
	{
		return;
	}
	UMurimUserSettings::SyncToEngineUserSettings(this, bApplyGraphicsCVars);
}
