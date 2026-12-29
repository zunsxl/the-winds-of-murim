#include "MurimGameModule.h"
#include "Core/MurimConstants.h"
#include "Engine/AssetManager.h"
#include "Engine/Engine.h"
#include "Engine/StreamableManager.h"
#include "Fonts/FontCache.h"
#include "Framework/Application/SlateApplication.h"
#include "Misc/App.h"
#include "Misc/CoreDelegates.h"
#include "Misc/PackageName.h"
#include "Modules/ModuleManager.h"
#include "Rendering/SlateRenderer.h"
#include "Settings/MurimUserSettings.h"
#include "UnrealClient.h"

namespace
{
bool GBootGcPauseOwned = false;

bool IsPackagedRenderableBoot()
{
	return !GIsEditor && !IsRunningCommandlet() && !GIsAutomationTesting && FApp::CanEverRender();
}

void FlushPendingStartupFontCache()
{
	if (!FSlateApplication::IsInitialized())
	{
		return;
	}
	if (FSlateRenderer* Renderer = FSlateApplication::Get().GetRenderer())
	{
		Renderer->GetFontCache()->ConditionalFlushCache();
	}
}

void CollectTitleBootPreloadPaths(TArray<FSoftObjectPath>& OutPaths)
{
	// MurimDisplay (4.37 MB CJK face) is deferred off Warm Title boot and async-preloaded after LiftLoadingCover().
	static const TCHAR* const BootAssetPaths[] = {
	    MurimAssetPaths::MpcWorldState,
	    MurimAssetPaths::MpcSJMotion,
	    TEXT("/Game/UI/Fonts/MurimBody.MurimBody"),
	    TEXT("/Game/UI/Textures/Title/T_UI_TitleWordmark.T_UI_TitleWordmark"),
	    TEXT("/Game/UI/Textures/Title/T_UI_TitlePanel.T_UI_TitlePanel"),
	    TEXT("/Game/UI/Textures/Title/T_UI_PrimaryBtnFrame.T_UI_PrimaryBtnFrame"),
	    TEXT("/Game/UI/Textures/Panels/T_UI_DividerLine.T_UI_DividerLine"),
	    TEXT("/Game/UI/Textures/Panels/T_UI_Cursor_Default.T_UI_Cursor_Default"),
	    TEXT("/Game/UI/Textures/States/T_UI_State_Idle.T_UI_State_Idle"),
	    TEXT("/Game/UI/Textures/States/T_UI_State_Hover.T_UI_State_Hover"),
	    TEXT("/Game/UI/Textures/States/T_UI_State_Pressed.T_UI_State_Pressed"),
	    TEXT("/Game/UI/Textures/States/T_UI_State_Disabled.T_UI_State_Disabled"),
	};

	OutPaths.Reserve(UE_ARRAY_COUNT(BootAssetPaths));
	for (const TCHAR* AssetPath : BootAssetPaths)
	{
		const FString PackageName = FPackageName::ObjectPathToPackageName(FString(AssetPath));
		if (!PackageName.IsEmpty() && FPackageName::DoesPackageExist(PackageName))
		{
			OutPaths.Emplace(AssetPath);
		}
	}
}
} // namespace

namespace MurimBootGc
{
bool AcquirePause()
{
	if (!IsInGameThread() || GBootGcPauseOwned || !GEngine || GEngine->IsGarbageCollectionPaused())
	{
		return false;
	}
	GEngine->PauseGarbageCollection();
	GBootGcPauseOwned = true;
	return true;
}

bool ReleasePause()
{
	if (!IsInGameThread() || !GBootGcPauseOwned)
	{
		return false;
	}
	GBootGcPauseOwned = false;
	if (GEngine && GEngine->IsGarbageCollectionPaused())
	{
		GEngine->ResumeGarbageCollection();
	}
	return true;
}

bool IsPauseOwned()
{
	return IsInGameThread() && GBootGcPauseOwned;
}
} // namespace MurimBootGc

class FMurimGameModule : public FDefaultGameModuleImpl
{
public:
	virtual void StartupModule() override
	{
		FDefaultGameModuleImpl::StartupModule();
		if (IsPackagedRenderableBoot())
		{
			UMurimUserSettings::PreloadEarlyStartupSettings();
			PostEngineInitHandle =
			    FCoreDelegates::GetOnPostEngineInit().AddRaw(this, &FMurimGameModule::HandlePostEngineInit);
			EngineLoopInitCompleteHandle = FCoreDelegates::OnFEngineLoopInitComplete.AddRaw(
			    this, &FMurimGameModule::HandleEngineLoopInitComplete);
		}
	}

	virtual void ShutdownModule() override
	{
		if (EngineLoopInitCompleteHandle.IsValid())
		{
			FCoreDelegates::OnFEngineLoopInitComplete.Remove(EngineLoopInitCompleteHandle);
			EngineLoopInitCompleteHandle.Reset();
		}
		if (PostEngineInitHandle.IsValid())
		{
			FCoreDelegates::GetOnPostEngineInit().Remove(PostEngineInitHandle);
			PostEngineInitHandle.Reset();
		}
		if (BootPreloadHandle.IsValid())
		{
			BootPreloadHandle->CancelHandle();
			BootPreloadHandle.Reset();
		}
		MurimBootGc::ReleasePause();
		UMurimUserSettings::ShutdownDeferredConfigSave();
		FDefaultGameModuleImpl::ShutdownModule();
	}

private:
	void HandleEngineLoopInitComplete()
	{
		if (!IsPackagedRenderableBoot())
		{
			return;
		}
		// Override LaunchEngineLoop's hardcoded 3-frame movie present suppression (no startup movie).
		FViewport::SetGameRenderingEnabled(true, 0);
	}

	void HandlePostEngineInit()
	{
		if (!IsPackagedRenderableBoot())
		{
			return;
		}

		// Flush PreInit culture-change FontCache invalidation while RenderThread is idle before LoadMap.
		FlushPendingStartupFontCache();

		// Stream Title UI assets and world MPCs in parallel with LoadMap instead of serial LoadSynchronous flushes.
		if (UAssetManager::IsInitialized())
		{
			TArray<FSoftObjectPath> PreloadPaths;
			CollectTitleBootPreloadPaths(PreloadPaths);
			if (!PreloadPaths.IsEmpty())
			{
				BootPreloadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
				    MoveTemp(PreloadPaths), FStreamableDelegate(), FStreamableManager::AsyncLoadHighPriority);
			}
		}

		// Skip redundant synchronous CollectGarbage + FlushRenderingCommands in UEngine::LoadMap() when
		// transitioning off the empty boot world (/Temp/Untitled_0); resumed cleanly via MurimBootGc::ReleasePause().
		MurimBootGc::AcquirePause();
	}

	FDelegateHandle PostEngineInitHandle;
	FDelegateHandle EngineLoopInitCompleteHandle;
	TSharedPtr<FStreamableHandle> BootPreloadHandle;
};

IMPLEMENT_PRIMARY_GAME_MODULE(FMurimGameModule, MurimGame, "MurimGame");
