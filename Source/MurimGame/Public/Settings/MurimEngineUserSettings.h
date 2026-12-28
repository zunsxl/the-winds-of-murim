#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameUserSettings.h"
#include "MurimEngineUserSettings.generated.h"

/**
 * Engine UGameUserSettings subclass registered via GameUserSettingsClassName so UGameEngine::Init()
 * reflects the saved UMurimUserSettings preset (Epic/Low/etc.) before LoadMap, avoiding a redundant
 * post-LoadMap scalability, VSM, Lumen, and SDF rebuild.
 */
UCLASS(Config = GameUserSettings)
class MURIMGAME_API UMurimEngineUserSettings : public UGameUserSettings
{
	GENERATED_BODY()

public:
	virtual void LoadSettings(bool bForceReload = false) override;
	virtual void ApplyNonResolutionSettings() override;

private:
	void SyncSavedMurimSettings(bool bApplyGraphicsCVars);
};
