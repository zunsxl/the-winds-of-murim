#include "CoreMinimal.h"
#include "Misc/App.h"
#include "Modules/ModuleManager.h"
#include "Settings/MurimUserSettings.h"

class FMurimGameModule : public FDefaultGameModuleImpl
{
public:
	virtual void StartupModule() override
	{
		FDefaultGameModuleImpl::StartupModule();
		if (!GIsEditor && !IsRunningCommandlet() && !GIsAutomationTesting && FApp::CanEverRender())
		{
			UMurimUserSettings::PreloadEarlyStartupSettings();
		}
	}
};

IMPLEMENT_PRIMARY_GAME_MODULE(FMurimGameModule, MurimGame, "MurimGame");
