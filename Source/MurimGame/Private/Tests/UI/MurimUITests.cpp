#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/ComboBoxString.h"
#include "Components/Image.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/UserInterfaceSettings.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "Input/Events.h"
#include "Layout/ArrangedChildren.h"
#include "Misc/App.h"
#include "Misc/AutomationTest.h"
#include "Tests/MurimCityDataScope.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RenderingThread.h"
#include "Settings/MurimUserSettings.h"
#include "Slate/WidgetRenderer.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "TextureResource.h"
#include "UI/MurimCompassWidget.h"
#include "UI/MurimCursorWidget.h"
#include "UI/MurimHudBarWidget.h"
#include "UI/MurimPassTimeModalWidget.h"
#include "UI/MurimPauseMenuWidget.h"
#include "UI/MurimReticlePromptWidget.h"
#include "UI/MurimSettingsModalWidget.h"
#include "UI/MurimTitleScreenWidget.h"
#include "UI/MurimUIStyleHelper.h"
#include "UI/MurimUISubsystem.h"

namespace
{
constexpr EAutomationTestFlags GMurimUiTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

struct FMurimUiTestRig
{
	TUniquePtr<FMurimScopedTestWorld> ScopedWorld;
	UWorld* World = nullptr;
	AMurimGameMode* GM = nullptr;
	AMurimPlayerController* PC = nullptr;
	AMurimGhostCamera* GhostCamera = nullptr;
	UMurimTimeWeatherSubsystem* TW = nullptr;
	UMurimUISubsystem* UI = nullptr;

	bool Init()
	{
		ScopedWorld = MakeUnique<FMurimScopedTestWorld>(false, AMurimGameMode::StaticClass());
		World = ScopedWorld->World;
		if (!World)
		{
			return false;
		}
		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		PC = World->SpawnActor<AMurimPlayerController>(AMurimPlayerController::StaticClass(), FVector::ZeroVector,
		                                               FRotator::ZeroRotator, SpawnParams);
		World->InitializeActorsForPlay(FURL());
		World->BeginPlay();

		GM = World->GetAuthGameMode<AMurimGameMode>();
		TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
		UI = World->GetSubsystem<UMurimUISubsystem>();
		GhostCamera = GM ? GM->GetGhostCamera() : nullptr;
		if (UI)
		{
			UI->EnsureUiInitialized();
		}
		return GM && PC && GhostCamera && TW && UI;
	}
};

void VerifyScalabilityAndCvarsT18(FAutomationTestBase& Test, const FString& TempIni)
{
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	Test.TestNotNull(TEXT("T-ENG-18 UMurimUserSettings valid"), Settings);
	if (!Settings)
	{
		return;
	}

	const EMurimGraphicsQualityPreset Presets[] = {
	    EMurimGraphicsQualityPreset::Low, EMurimGraphicsQualityPreset::Medium, EMurimGraphicsQualityPreset::High,
	    EMurimGraphicsQualityPreset::Epic, EMurimGraphicsQualityPreset::Cinematic};
	for (const EMurimGraphicsQualityPreset Preset : Presets)
	{
		FMurimDisplayGraphicsSettings DG = Settings->GetDisplayGraphicsSettings();
		DG.GraphicsQualityPreset = Preset;
		DG.UpscalerMode = EMurimUpscalerMode::TSR;
		DG.RenderScalePct = 75.0f;
		DG.UpscalerSharpness = 0.60f;
		Settings->ApplyDisplayAndGraphicsSettings(DG, TempIni);
		Test.TestEqual(TEXT("T-ENG-18 Scalability ViewDistanceQuality synced"),
		               Scalability::GetQualityLevels().ViewDistanceQuality, static_cast<int32>(Preset));
	}

	const IConsoleVariable* ScreenPctCvar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
	const IConsoleVariable* SharpenCvar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Tonemapper.Sharpen"));
	Test.TestNotNull(TEXT("T-ENG-18 r.ScreenPercentage CVar exists"), ScreenPctCvar);
	Test.TestNotNull(TEXT("T-ENG-18 r.Tonemapper.Sharpen CVar exists"), SharpenCvar);
	if (ScreenPctCvar && SharpenCvar)
	{
		Test.TestTrue(TEXT("T-ENG-18 r.ScreenPercentage == 75"),
		              FMath::IsNearlyEqual(ScreenPctCvar->GetFloat(), 75.0f, 0.5f));
		Test.TestTrue(TEXT("T-ENG-18 r.Tonemapper.Sharpen == 0.60"),
		              FMath::IsNearlyEqual(SharpenCvar->GetFloat(), 0.60f, 0.02f));
	}
	Test.TestFalse(TEXT("T-ENG-18 Render scale disabled for DLAA"),
	               UMurimUserSettings::IsRenderScaleSliderEnabled(EMurimUpscalerMode::DLAA));
	Test.TestTrue(TEXT("T-ENG-18 TSR always supported"),
	              UMurimUserSettings::IsUpscalerModeSupported(EMurimUpscalerMode::TSR));
}

void VerifyDropdownAndContrastT18(FAutomationTestBase& Test, UMurimSettingsModalWidget* Modal,
                                  const UMurimUIStyleHelper* Helper)
{
	if (!Modal || !Modal->WidgetTree || !Helper)
	{
		return;
	}
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	const TCHAR* ComboNames[] = {TEXT("WindowModeCombo"), TEXT("ResolutionCombo"), TEXT("QualityPresetCombo"),
	                             TEXT("UpscalerModeCombo")};
	for (const TCHAR* Name : ComboNames)
	{
		const UComboBoxString* Combo = Cast<UComboBoxString>(Modal->WidgetTree->FindWidget(Name));
		Test.TestNotNull(TEXT("T-ENG-18 ComboBox widget exists"), Combo);
		if (!Combo)
		{
			continue;
		}
		const FLinearColor FgColor = Combo->GetForegroundColor().GetSpecifiedColor();
		Test.TestFalse(TEXT("T-ENG-18 ComboBox foreground is not black"), FgColor.Equals(FLinearColor::Black, 0.05f));
		Test.TestTrue(TEXT("T-ENG-18 ComboBox foreground is warm ivory"), FgColor.Equals(Theme.WarmIvoryText, 1e-3f));
		Test.TestTrue(TEXT("T-ENG-18 ComboBox OnGenerateWidgetEvent bound"), Combo->OnGenerateWidgetEvent.IsBound());
	}

	const auto ComputeContrastOverSnow = [](const FLinearColor& Fg, const FLinearColor& Bg) -> float
	{
		const float Alpha = FMath::Clamp(Bg.A, 0.0f, 1.0f);
		const FLinearColor Snow(0.90f, 0.90f, 0.90f, 1.0f);
		const FLinearColor EffectiveBg(Bg.R * Alpha + Snow.R * (1.0f - Alpha), Bg.G * Alpha + Snow.G * (1.0f - Alpha),
		                               Bg.B * Alpha + Snow.B * (1.0f - Alpha), 1.0f);
		const float LumFg = 0.2126f * Fg.R + 0.7152f * Fg.G + 0.0722f * Fg.B;
		const float LumBg = 0.2126f * EffectiveBg.R + 0.7152f * EffectiveBg.G + 0.0722f * EffectiveBg.B;
		return (FMath::Max(LumFg, LumBg) + 0.05f) / (FMath::Min(LumFg, LumBg) + 0.05f);
	};

	const FMurimControlVisualSpec DisSpec = Helper->GetControlVisualSpec(EMurimControlState::Disabled);
	Test.TestTrue(TEXT("T-ENG-18 Disabled button contrast >= 4.5:1 over Winter snow"),
	              ComputeContrastOverSnow(DisSpec.TextColor, DisSpec.BackgroundColor) >= 4.5f);
	const float LumFg = 0.2126f * DisSpec.TextColor.R + 0.7152f * DisSpec.TextColor.G + 0.0722f * DisSpec.TextColor.B;
	const float LumBg =
	    0.2126f * DisSpec.BackgroundColor.R + 0.7152f * DisSpec.BackgroundColor.G + 0.0722f * DisSpec.BackgroundColor.B;
	const float DisabledButtonContrast = (FMath::Max(LumFg, LumBg) + 0.05f) / (FMath::Min(LumFg, LumBg) + 0.05f);
	Test.TestTrue(TEXT("T-ENG-18 Disabled Apply text contrast >= 4.5:1 over #1E1C1A card"),
	              DisabledButtonContrast >= 4.5f);
	if (const UWidget* ApplyWidget = Modal->WidgetTree->FindWidget(TEXT("DisplayApplyBtn")))
	{
		Test.TestEqual(
		    TEXT("T-ENG-18 Disabled Apply button uses HitTestInvisible without Slate DisabledEffect dimming"),
		    static_cast<uint8>(ApplyWidget->GetVisibility()), static_cast<uint8>(ESlateVisibility::HitTestInvisible));
	}
}

void CollectInteractiveBoundsRecursive(const TSharedRef<SWidget>& Widget, const FGeometry& Geo,
                                       TArray<TPair<FName, FSlateRect>>& OutControls)
{
	if (Widget->GetVisibility() == EVisibility::Collapsed || Widget->GetVisibility() == EVisibility::Hidden)
	{
		return;
	}
	const FName TypeName = Widget->GetType();
	if (TypeName == TEXT("SButton") || TypeName == TEXT("SCheckBox") || TypeName == TEXT("SSlider") ||
	    TypeName == TEXT("SComboButton") || TypeName == TEXT("STextBlock"))
	{
		OutControls.Emplace(TypeName, Geo.GetLayoutBoundingRect());
		if (TypeName != TEXT("STextBlock"))
		{
			return;
		}
	}
	FArrangedChildren Arranged(EVisibility::All);
	Widget->ArrangeChildren(Geo, Arranged);
	for (int32 Idx = 0; Idx < Arranged.Num(); ++Idx)
	{
		const FArrangedWidget& Child = Arranged[Idx];
		CollectInteractiveBoundsRecursive(Child.Widget, Child.Geometry, OutControls);
	}
}

void VerifyWidgetTreeFitsViewport(FAutomationTestBase& Test, UUserWidget* Widget, const FIntPoint& Vp, float DpiScale,
                                  UTextureRenderTarget2D* RT, FWidgetRenderer& Renderer, bool bCheckControlsDisjoint)
{
	if (!Widget)
	{
		return;
	}
	const FVector2D LocalVpSize = FVector2D(Vp) / DpiScale;
	const FGeometry RootGeo = FGeometry::MakeRoot(LocalVpSize, FSlateLayoutTransform(DpiScale));
	const FSlateRect ViewportRect(0.0f, 0.0f, static_cast<float>(Vp.X), static_cast<float>(Vp.Y));

	TSharedRef<SWidget> SlateRoot = Widget->TakeWidget();
	SlateRoot->SlatePrepass(DpiScale);
	Renderer.DrawWidget(RT, SlateRoot, DpiScale, LocalVpSize, 0.016f);

	const FVector2D Desired = SlateRoot->GetDesiredSize();
	Test.TestTrue(TEXT("T-ENG-18 Desired width fits scaled viewport"), Desired.X <= LocalVpSize.X + 1.0f);
	Test.TestTrue(TEXT("T-ENG-18 Desired height fits scaled viewport"), Desired.Y <= LocalVpSize.Y + 1.0f);

	if (!bCheckControlsDisjoint)
	{
		return;
	}

	TArray<TPair<FName, FSlateRect>> ControlRects;
	CollectInteractiveBoundsRecursive(SlateRoot, RootGeo, ControlRects);
	for (int32 i = 0; i < ControlRects.Num(); ++i)
	{
		const FSlateRect& R = ControlRects[i].Value;
		Test.TestTrue(TEXT("T-ENG-18 Control rect has positive area"), R.GetSize().X > 2.0f && R.GetSize().Y > 2.0f);
		Test.TestTrue(TEXT("T-ENG-18 Control rect within viewport"),
		              R.Left >= ViewportRect.Left - 2.0f && R.Top >= ViewportRect.Top - 2.0f &&
		                  R.Right <= ViewportRect.Right + 2.0f && R.Bottom <= ViewportRect.Bottom + 2.0f);
		if (ControlRects[i].Key == TEXT("STextBlock"))
		{
			continue;
		}
		for (int32 j = i + 1; j < ControlRects.Num(); ++j)
		{
			if (ControlRects[j].Key == TEXT("STextBlock"))
			{
				continue;
			}
			const FSlateRect& Other = ControlRects[j].Value;
			const FSlateRect Shrunk(R.Left + 1.0f, R.Top + 1.0f, R.Right - 1.0f, R.Bottom - 1.0f);
			const bool bDisjoint = (Shrunk.Right <= Other.Left + 0.5f) || (Other.Right <= Shrunk.Left + 0.5f) ||
			                       (Shrunk.Bottom <= Other.Top + 0.5f) || (Other.Bottom <= Shrunk.Top + 0.5f);
			Test.TestTrue(TEXT("T-ENG-18 No overlap between interactive siblings"), bDisjoint);
		}
	}
}

void VerifyMultiAspectBoundsT18(FAutomationTestBase& Test, FMurimUiTestRig& Setup)
{
	UMurimSettingsModalWidget* Modal = Setup.UI->GetSettingsModalWidget();
	UMurimPassTimeModalWidget* PassTime = Setup.UI->GetPassTimeModalWidget();
	UMurimHudBarWidget* HudBar = Setup.UI->GetHudBarWidget();
	UMurimCompassWidget* Compass = Setup.UI->GetCompassWidget();
	UMurimReticlePromptWidget* Reticle = Setup.UI->GetReticlePromptWidget();
	if (!Modal || !PassTime || !HudBar || !Compass || !Reticle)
	{
		return;
	}

	const FIntPoint Viewports[] = {FIntPoint(1280, 720), FIntPoint(1920, 1080), FIntPoint(1920, 1200),
	                               FIntPoint(2560, 1440), FIntPoint(3440, 1440)};
	const EMurimSettingsTab Tabs[] = {EMurimSettingsTab::Display, EMurimSettingsTab::Graphics,
	                                  EMurimSettingsTab::Camera, EMurimSettingsTab::ControlsReference};
	const UUserInterfaceSettings* UiSettings = GetDefault<UUserInterfaceSettings>();

	for (const FIntPoint& Vp : Viewports)
	{
		const float CurveDpi = UiSettings ? FMath::Max(0.5f, UiSettings->GetDPIScaleBasedOnSize(Vp)) : 1.0f;
		UTextureRenderTarget2D* RT = NewObject<UTextureRenderTarget2D>(GetTransientPackage());
		RT->RenderTargetFormat = RTF_RGBA8;
		RT->ClearColor = FLinearColor(0.05f, 0.05f, 0.05f, 1.0f);
		RT->InitAutoFormat(Vp.X, Vp.Y);
		RT->UpdateResourceImmediate(true);
		FWidgetRenderer Renderer(true, true);

		for (const EMurimSettingsTab Tab : Tabs)
		{
			Modal->SelectTab(Tab);
			VerifyWidgetTreeFitsViewport(Test, Modal, Vp, CurveDpi, RT, Renderer, true);
		}
		VerifyWidgetTreeFitsViewport(Test, PassTime, Vp, CurveDpi, RT, Renderer, true);
		VerifyWidgetTreeFitsViewport(Test, HudBar, Vp, CurveDpi, RT, Renderer, false);
		VerifyWidgetTreeFitsViewport(Test, Compass, Vp, CurveDpi, RT, Renderer, false);
		VerifyWidgetTreeFitsViewport(Test, Reticle, Vp, CurveDpi, RT, Renderer, false);
	}
}

bool CaptureWidgetToBitmap(UUserWidget* Widget, int32 W, int32 H, TArray<FColor>& OutBitmap,
                           FLinearColor ClearCol = FLinearColor(0.07f, 0.068f, 0.065f, 1.0f))
{
	if (!Widget || W <= 0 || H <= 0)
	{
		return false;
	}
	UTextureRenderTarget2D* RT = NewObject<UTextureRenderTarget2D>(GetTransientPackage());
	RT->RenderTargetFormat = RTF_RGBA8;
	RT->ClearColor = ClearCol;
	RT->InitAutoFormat(W, H);
	RT->UpdateResourceImmediate(true);

	FWidgetRenderer* Renderer = new FWidgetRenderer(true, false);
	Renderer->DrawWidget(RT, Widget->TakeWidget(), FVector2D(W, H), 0.0f);
	FlushRenderingCommands();
	delete Renderer;

	FTextureRenderTargetResource* Res = RT->GameThread_GetRenderTargetResource();
	if (!Res || !Res->ReadPixels(OutBitmap))
	{
		return false;
	}
	return OutBitmap.Num() == W * H;
}

void AlphaCompositeOver(const TArray<FColor>& TopLayer, TArray<FColor>& BottomLayer)
{
	const int32 Count = FMath::Min(TopLayer.Num(), BottomLayer.Num());
	for (int32 Idx = 0; Idx < Count; ++Idx)
	{
		const FColor& Src = TopLayer[Idx];
		if (Src.A == 0)
		{
			continue;
		}
		if (Src.A == 255)
		{
			BottomLayer[Idx] = Src;
			continue;
		}
		FColor& Dst = BottomLayer[Idx];
		const float A = static_cast<float>(Src.A) / 255.0f;
		const float InvA = 1.0f - A;
		Dst.R = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(Src.R * A + Dst.R * InvA), 0, 255));
		Dst.G = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(Src.G * A + Dst.G * InvA), 0, 255));
		Dst.B = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(Src.B * A + Dst.B * InvA), 0, 255));
		Dst.A = 255;
	}
}

struct FPixelCanvas
{
	TArray<FColor>& Pixels;
	int32 Width = 0;
	int32 Height = 0;
};

void BlitTile(const FPixelCanvas& Src, FPixelCanvas Dst, const FIntPoint& Origin, const FIntPoint& TileSize)
{
	for (int32 Y = 0; Y < TileSize.Y; ++Y)
	{
		const int32 DstY = Origin.Y + Y;
		if (DstY < 0 || DstY >= Dst.Height)
		{
			continue;
		}
		const int32 SrcY = FMath::Clamp((Y * Src.Height) / TileSize.Y, 0, Src.Height - 1);
		for (int32 X = 0; X < TileSize.X; ++X)
		{
			const int32 DstX = Origin.X + X;
			if (DstX < 0 || DstX >= Dst.Width)
			{
				continue;
			}
			const int32 SrcX = FMath::Clamp((X * Src.Width) / TileSize.X, 0, Src.Width - 1);
			FColor Px = Src.Pixels[SrcY * Src.Width + SrcX];
			Px.A = 255;
			Dst.Pixels[DstY * Dst.Width + DstX] = Px;
		}
	}
}
} // namespace

// T-ENG-07: Lean HUD exploration badge bindings (Year/Season/Day, phase dial, weather; ZERO clock/menu buttons).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHudBarBindingT07Test, "MurimGame.UI.T_ENG_07_HudBarLeanExplorationBadge",
                                 GMurimUiTestFlags)

bool FMurimHudBarBindingT07Test::RunTest(const FString& Parameters)
{
	const FString ThemePath = UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::UiThemeConfig);
	const int64 ThemeBytes = IFileManager::Get().FileSize(*ThemePath);
	TestTrue(TEXT("T-ENG-07 UIThemeConfig.json exists and <= 64 KiB"),
	         ThemeBytes > 0 && ThemeBytes <= MurimConfigLimits::MaxJsonFileBytes);

	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-07 Test world and UI subsystem initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	UMurimUIStyleHelper* Helper = Setup.UI->GetStyleHelper();
	TestNotNull(TEXT("T-ENG-07 StyleHelper valid"), Helper);
	TestTrue(TEXT("T-ENG-07 UIThemeConfig.json loaded cleanly"), Helper && Helper->DidLoadFromDisk());
	if (Helper)
	{
		TestEqual(TEXT("T-ENG-07 UIThemeConfig schemaVersion == 1"), Helper->GetTheme().SchemaVersion, 1);
		TestTrue(TEXT("T-ENG-07 Cursor default hotspot (0.0625, 0.0625)"),
		         Helper->GetTheme().CursorDefaultHotspot.Equals(FVector2D(0.0625, 0.0625), 1e-4));
	}

	Setup.GM->StartNewSession();
	UMurimHudBarWidget* Hud = Setup.UI->GetHudBarWidget();
	TestNotNull(TEXT("T-ENG-07 HudBarWidget exists"), Hud);
	if (!Hud)
	{
		return false;
	}

	TestEqual(TEXT("T-ENG-07 Initial calendar text"), Hud->GetCalendarText(),
	          FString(TEXT("Year 1 \u00B7 Spring \u00B7 Day 1")));
	TestEqual(TEXT("T-ENG-07 Initial phase Day"), Hud->GetDayPhaseText(), FString(TEXT("Day")));
	TestEqual(TEXT("T-ENG-07 Initial weather Clear"), Hud->GetWeatherText(), FString(TEXT("Clear")));
	TestTrue(TEXT("T-ENG-07 Initial dial angle == 120.0 deg (14400/43200 = 08:00)"),
	         FMath::IsNearlyEqual(Hud->GetSunMoonDialAngleDeg(), 120.0f, 0.5f));
	TestFalse(TEXT("T-ENG-07 Retired speed/pause/menu buttons removed from HudBarWidget"),
	          Hud->HasAnyInteractiveButtons());
	TestFalse(TEXT("T-ENG-07 Duplicate SeasonLabelText removed"), Hud->HasDuplicateSeasonLabelWidget());
	TestTrue(TEXT("T-ENG-07 Dial sized for two-row badge (>= 60x60 px)"),
	         Hud->GetDialSizePx().X >= 60.0 && Hud->GetDialSizePx().Y >= 60.0);
	if (const UWidget* HudFrame = Hud->WidgetTree ? Hud->WidgetTree->FindWidget(TEXT("HudBarFrame")) : nullptr)
	{
		const UCanvasPanelSlot* BarSlot = Cast<UCanvasPanelSlot>(HudFrame->Slot);
		TestNotNull(TEXT("T-ENG-07 HudBarFrame lives in CanvasPanelSlot"), BarSlot);
		if (BarSlot)
		{
			const FAnchors Anchors = BarSlot->GetAnchors();
			const FVector2D Align = BarSlot->GetAlignment();
			TestTrue(TEXT("T-ENG-07 ART-012 8C anchored at lower-left"),
			         Anchors.Minimum.X <= 0.05f && Anchors.Minimum.Y >= 0.90f && Align.X <= 0.1f && Align.Y >= 0.95f);
		}
		TestNotNull(TEXT("T-ENG-07 ART-012 8C two-row calendar row present"),
		            Hud->WidgetTree->FindWidget(TEXT("HudCalendarRow")));
		TestNotNull(TEXT("T-ENG-07 ART-012 8C two-row status row present"),
		            Hud->WidgetTree->FindWidget(TEXT("HudStatusRow")));
	}

#if !UE_BUILD_SHIPPING
	const EMurimSeason Seasons[] = {EMurimSeason::Spring, EMurimSeason::Summer, EMurimSeason::Autumn,
	                                EMurimSeason::Winter};
	const TCHAR* SeasonNames[] = {TEXT("Spring"), TEXT("Summer"), TEXT("Autumn"), TEXT("Winter")};
	const int32 PhaseTicks[] = {10800, 21600, 34200, 39600};
	const TCHAR* PhaseNames[] = {TEXT("Dawn"), TEXT("Day"), TEXT("Dusk"), TEXT("Night")};
	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		Setup.TW->ForceClockState(1, Seasons[Idx], Idx + 1, PhaseTicks[Idx]);
		Hud->RefreshFromTimeWeather();
		TestEqual(TEXT("T-ENG-07 Season label matches"), Hud->GetSeasonText(), FString(SeasonNames[Idx]));
		TestEqual(TEXT("T-ENG-07 Phase label matches"), Hud->GetDayPhaseText(), FString(PhaseNames[Idx]));
		const float ExpectedDial = (static_cast<float>(PhaseTicks[Idx]) / 43200.0f) * 360.0f;
		TestTrue(TEXT("T-ENG-07 Dial angle matches 43200-tick TimeOfDay01"),
		         FMath::IsNearlyEqual(Hud->GetSunMoonDialAngleDeg(), ExpectedDial, 0.5f));
	}
#endif

	return !HasAnyErrors();
}

// T-ENG-08: Horizontal Compass Ribbon heading tracking (Yaw=-90->N) + quiet 6-district subtitle updates.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCompassRibbonAndDistrictT08Test,
                                 "MurimGame.UI.T_ENG_08_CompassRibbonAndDistricts", GMurimUiTestFlags)

bool FMurimCompassRibbonAndDistrictT08Test::RunTest(const FString& Parameters)
{
	// Centroids of the v0.2.20 city. T_ENG_32 names the district of every lot in the shipped one.
	const FMurimScopedCityData CityData(EMurimCityData::InspectionCity);
	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-08 Test rig initialized"), Setup.Init());
	if (!Setup.UI || !Setup.GhostCamera)
	{
		return false;
	}

	Setup.GM->StartNewSession();
	UMurimCompassWidget* Compass = Setup.UI->GetCompassWidget();
	TestNotNull(TEXT("T-ENG-08 CompassWidget exists"), Compass);
	if (!Compass)
	{
		return false;
	}

	if (Compass->WidgetTree)
	{
		TestNotNull(TEXT("T-ENG-08 CompassTrackCanvas exists (auto-sized 360 deg strip host)"),
		            Compass->WidgetTree->FindWidget(TEXT("CompassTrackCanvas")));
		TestNotNull(TEXT("T-ENG-08 CompassTrackOverlay exists"),
		            Compass->WidgetTree->FindWidget(TEXT("CompassTrackOverlay")));
		TestNotNull(TEXT("T-ENG-08 CompassTicksStrip exists"),
		            Compass->WidgetTree->FindWidget(TEXT("CompassTicksStrip")));
		const UWidget* LabelsStrip = Compass->WidgetTree->FindWidget(TEXT("CompassCardinalLabelsStrip"));
		TestNotNull(TEXT("T-ENG-08 CompassCardinalLabelsStrip always present"), LabelsStrip);
		TestTrue(TEXT("T-ENG-08 CompassCardinalLabelsStrip visible"),
		         LabelsStrip && LabelsStrip->GetVisibility() != ESlateVisibility::Collapsed);
		const UBorder* DistFrame = Cast<UBorder>(Compass->WidgetTree->FindWidget(TEXT("CompassDistrictSubtitleFrame")));
		TestNotNull(TEXT("T-ENG-08 CompassDistrictSubtitleFrame lacquer backing exists"), DistFrame);
		TestTrue(TEXT("T-ENG-08 CompassDistrictSubtitleFrame encloses CompassDistrictLabel"),
		         DistFrame && DistFrame->GetContent() == Compass->WidgetTree->FindWidget(TEXT("CompassDistrictLabel")));
		if (const UWidget* TrackOverlay = Compass->WidgetTree->FindWidget(TEXT("CompassTrackOverlay")))
		{
			TSharedRef<SWidget> TrackSlate = const_cast<UWidget*>(TrackOverlay)->TakeWidget();
			TrackSlate->SlatePrepass(1.0f);
			TestTrue(TEXT("T-ENG-08 Compass track desired width spans full 5760 px strip (zero left gap)"),
			         TrackSlate->GetDesiredSize().X >= 5759.0f);
		}
	}

	if (UMurimReticlePromptWidget* Reticle = Setup.UI->GetReticlePromptWidget())
	{
		TestTrue(TEXT("T-ENG-08 Live HUD shows persistent ART-029 idle reticle"),
		         Reticle->GetVisibility() != ESlateVisibility::Collapsed);
		TestNotNull(TEXT("T-ENG-08 ReticleContrastHalo exists for day/night readability"),
		            Reticle->WidgetTree ? Reticle->WidgetTree->FindWidget(TEXT("ReticleContrastHalo")) : nullptr);
		TestEqual(TEXT("T-ENG-08 Idle reticle uses ReticleIdlePath"), Reticle->GetReticleTexturePath(),
		          Setup.UI->GetStyleHelper()->GetTheme().ReticleIdlePath);
	}

#if !UE_BUILD_SHIPPING
	// HeadingFromNorthDeg = WrapAngle360(Yaw + 90): -90->0 (N), 0->90 (E), +90->180 (S), 180->270 (W)
	// Also verify BF-02 problem yaws (93.2, 96.0, 175.0, 205.0) stay within symmetric [-720, +720] px translation band.
	const double YawSamples[] = {-90.0, 0.0, 90.0, 180.0, 45.0, 315.0, 93.2, 96.0, 175.0, 205.0};
	const double ExpHeadings[] = {0.0, 90.0, 180.0, 270.0, 135.0, 45.0, 183.2, 186.0, 265.0, 295.0};
	for (int32 Idx = 0; Idx < 10; ++Idx)
	{
		Compass->UpdateFromCameraAndDistrict(static_cast<float>(YawSamples[Idx]),
		                                     TEXT("Twin-Ford Wharves & Timber Docks"));
		TestTrue(TEXT("T-ENG-08 HeadingFromNorthDeg matches Wrap360(Yaw + 90) within 0.2 deg"),
		         FMath::IsNearlyEqual(Compass->GetHeadingFromNorthDeg(), static_cast<float>(ExpHeadings[Idx]), 0.2f));
		TestTrue(TEXT("T-ENG-08 Compass strip translation stays within [-720, +720] px across 360 deg"),
		         FMath::Abs(Compass->GetStripTranslationPx()) <= 720.5f);
	}

	// Cross through all 6 district centroids & confirm quiet subtitle updates
	const FVector DistrictCentroids[6] = {FVector(-16750.0, -6000.0, 350.0), FVector(-750.0, 750.0, 450.0),
	                                      FVector(3500.0, -21250.0, 600.0),  FVector(10750.0, 750.0, 950.0),
	                                      FVector(19250.0, -6000.0, 1500.0), FVector(-1000.0, 22000.0, 2000.0)};
	const TCHAR* ExpectedNames[6] = {TEXT("Twin-Ford Wharves & Timber Docks"), TEXT("Canal Market & Arch Bridges"),
	                                 TEXT("Guild & Maritime Customs Quarter"), TEXT("Lantern & Grand Teahouse Street"),
	                                 TEXT("Terraced Residential Lanes"),       TEXT("Harbor Shrine & Signal Tower")};
	for (int32 Idx = 0; Idx < 6; ++Idx)
	{
		Setup.GhostCamera->SetCameraPoseForPlaytest(DistrictCentroids[Idx].X, DistrictCentroids[Idx].Y,
		                                            DistrictCentroids[Idx].Z, -90.0, 0.0);
		Setup.TW->Tick(0.05f);
		Compass->SyncFromWorld();
		TestEqual(TEXT("T-ENG-08 District subtitle matches centroid district"), Compass->GetDistrictDisplayName(),
		          FString(ExpectedNames[Idx]));
	}
#endif

	return !HasAnyErrors();
}

// T-ENG-09: F10 hides HUD, [E] door / [T] PassTime / [Esc] Menu remain functional while HUD hidden, F10 restores.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimF10PreservedAcrossModalsT09Test,
                                 "MurimGame.UI.T_ENG_09_F10HudTogglePreservedAcrossModals", GMurimUiTestFlags)

bool FMurimF10PreservedAcrossModalsT09Test::RunTest(const FString& Parameters)
{
	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-09 Test rig initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	Setup.GM->StartNewSession();
	TestTrue(TEXT("T-ENG-09 HUD visible after Start"), Setup.UI->IsHudActuallyVisible());

	// F10 hides HUD
	Setup.GM->ToggleHudVisibility();
	TestTrue(TEXT("T-ENG-09 bHudHidden true"), Setup.GM->IsHudHidden());
	TestFalse(TEXT("T-ENG-09 HUD collapsed"), Setup.UI->IsHudActuallyVisible());

	// [T] opens PassTime & closes -> HUD stays hidden
	Setup.GM->HandlePassTimeTogglePressed();
	TestEqual(TEXT("T-ENG-09 PassTimeModal visible"),
	          static_cast<uint8>(Setup.UI->GetPassTimeModalWidget()->GetVisibility()),
	          static_cast<uint8>(ESlateVisibility::Visible));
	Setup.GM->HandleEscapePressed();
	TestTrue(TEXT("T-ENG-09 bHudHidden preserved after PassTime"), Setup.GM->IsHudHidden());
	TestFalse(TEXT("T-ENG-09 HUD stays hidden after PassTime close"), Setup.UI->IsHudActuallyVisible());

	// [Esc] PauseMenu opens & closes -> HUD stays hidden
	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-09 PauseMenu visible"), static_cast<uint8>(Setup.UI->GetPauseMenuWidget()->GetVisibility()),
	          static_cast<uint8>(ESlateVisibility::Visible));
	Setup.GM->HandleEscapePressed();
	TestFalse(TEXT("T-ENG-09 HUD stays hidden after PauseMenu close"), Setup.UI->IsHudActuallyVisible());

	// Second F10 restores HUD
	Setup.GM->ToggleHudVisibility();
	TestFalse(TEXT("T-ENG-09 bHudHidden false after restore"), Setup.GM->IsHudHidden());
	TestTrue(TEXT("T-ENG-09 HUD restored"), Setup.UI->IsHudActuallyVisible());

	// F10 hidden state resets cleanly on ReturnToTitle -> StartNewSession (AC-001 / T-ENG-09)
	Setup.GM->ToggleHudVisibility();
	TestTrue(TEXT("T-ENG-09 bHudHidden true before restart"), Setup.GM->IsHudHidden());
	Setup.GM->ReturnToTitle();
	Setup.GM->StartNewSession();
	TestFalse(TEXT("T-ENG-09 bHudHidden reset to false on Start"), Setup.GM->IsHudHidden());
	TestTrue(TEXT("T-ENG-09 HUD visible after Start"), Setup.UI->IsHudActuallyVisible());

	return !HasAnyErrors();
}

// T-ENG-10: IMC_ModalUI isolates live city camera, door, and HUD inputs behind Title/PassTime/Pause/Settings overlays.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimModalInputIsolationT10Test, "MurimGame.UI.T_ENG_10_ModalInputIsolation",
                                 GMurimUiTestFlags)

bool FMurimModalInputIsolationT10Test::RunTest(const FString& Parameters)
{
	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-10 Test rig initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	TestFalse(TEXT("T-ENG-10 LiveCity input disabled on TitleScreen"), Setup.PC->IsLiveCityInputEnabled());
	Setup.GM->ToggleHudVisibility();
	TestFalse(TEXT("T-ENG-10 F10 ignored on TitleScreen"), Setup.GM->IsHudHidden());

	Setup.GM->StartNewSession();
	TestTrue(TEXT("T-ENG-10 LiveCity input enabled after Start"), Setup.PC->IsLiveCityInputEnabled());

	const auto VerifyInputsBlockedInCurrentModal = [&Setup, this](const TCHAR* Tag)
	{
		const FMurimGhostCameraPose Before = Setup.GhostCamera->GetPose();
		Setup.PC->InjectSyntheticKeyAxis(1, 1, 1, true, false);
		Setup.PC->InjectSyntheticMouseLook(FVector2D(40.0f, -20.0f));
		Setup.PC->InjectSyntheticWheelSteps(3.0f);
		Setup.PC->TriggerReturnHome();
		Setup.PC->TriggerInteractDoor();
		Setup.PC->PlayerTick(0.05f);
		const FMurimGhostCameraPose After = Setup.GhostCamera->GetPose();
		TestTrue(Tag, FVector::Dist(FVector(Before.PositionCm.X, Before.PositionCm.Y, Before.PositionCm.Z),
		                            FVector(After.PositionCm.X, After.PositionCm.Y, After.PositionCm.Z)) < 1e-3);
		TestEqual(Tag, Before.YawDeg, After.YawDeg);
		TestEqual(Tag, Before.ActiveSessionSpeedCmPerSec, After.ActiveSessionSpeedCmPerSec);
	};

	Setup.GM->OpenPassTimeModal();
	TestFalse(TEXT("T-ENG-10 LiveCity disabled in PassTimeModal"), Setup.PC->IsLiveCityInputEnabled());
	VerifyInputsBlockedInCurrentModal(TEXT("T-ENG-10 Movement/Look/Wheel blocked in PassTimeModal"));
	Setup.GM->HandlePassTimeTogglePressed(); // T cancels PassTimeModal
	TestEqual(TEXT("T-ENG-10 [T] returns PassTimeModal -> LiveCity"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::LiveCity));

	Setup.GM->OpenPauseMenu();
	Setup.GM->HandlePassTimeTogglePressed(); // T ignored when PauseMenu open (only closes PassTimeModal)
	TestEqual(TEXT("T-ENG-10 [T] ignored in PauseMenu"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::PauseMenu));
	VerifyInputsBlockedInCurrentModal(TEXT("T-ENG-10 Movement blocked in PauseMenu"));

	Setup.GM->OpenSettingsModal(EMurimModalCaller::PauseMenu);
	VerifyInputsBlockedInCurrentModal(TEXT("T-ENG-10 Movement blocked in SettingsModal"));

	// Esc from Settings returns to PauseMenu, then Esc resumes LiveCity
	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-10 Esc returns Settings -> PauseMenu"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::PauseMenu));
	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-10 Esc resumes LiveCity"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::LiveCity));

	// Live focus loss clears held input, pauses world clock, blocks world input, and does NOT auto-resume on focus
	// return
	Setup.PC->InjectSyntheticKeyAxis(1, 0, 0, true, false);
	Setup.PC->SimulateApplicationFocusChanged(false);
	TestFalse(TEXT("T-ENG-10 Window focus cleared on focus loss"), Setup.PC->IsWindowFocused());
	TestTrue(TEXT("T-ENG-10 Live focus loss pauses clock"), Setup.TW->IsPaused());
	VerifyInputsBlockedInCurrentModal(TEXT("T-ENG-10 Movement blocked after focus loss"));
	Setup.PC->SimulateApplicationFocusChanged(true);
	TestTrue(TEXT("T-ENG-10 Focus return does not auto-resume"), Setup.TW->IsPaused());

	// Focus loss on TitleScreen never stacks PauseMenu
	Setup.GM->ReturnToTitle();
	Setup.PC->SimulateApplicationFocusChanged(false);
	TestEqual(TEXT("T-ENG-10 Title focus loss stays on TitleScreen"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::TitleScreen));

	return !HasAnyErrors();
}

namespace
{
// The hero rows of the Camera tab (v0.3.0): defaults, live apply, limits, saving and reset.
void VerifyHeroCameraRowsT11(FAutomationTestBase& Test, UMurimSettingsModalWidget* Modal, const FString& TempIni)
{
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	const FMurimHeroCameraOptions Fresh = UMurimUserSettings::GetHeroCameraOptions();
	Test.TestTrue(TEXT("T-ENG-11 Hero defaults: 75 degrees, 3.5 m, no recentring, right shoulder, blur on"),
	              Fresh.FovDeg == 75.0 && Fresh.DistanceScale == 1.0 && !Fresh.bRecenter && !Fresh.bLeftShoulder &&
	                  Fresh.bMotionBlur);
	Test.TestFalse(TEXT("T-ENG-11 Sprint is held by default"), Settings->IsSprintToggleEnabled());
	Test.TestTrue(TEXT("T-ENG-11 Settings and camera agree on the limits"),
	              MurimHeroSettingLimits::MinFovDeg == FMurimHeroCameraConfig{}.MinFovDeg &&
	                  MurimHeroSettingLimits::MaxFovDeg == FMurimHeroCameraConfig{}.MaxFovDeg &&
	                  FMath::IsNearlyEqual(MurimHeroSettingLimits::MinDistanceScale,
	                                       static_cast<float>(FMurimHeroCameraConfig{}.MinDistanceScale)) &&
	                  FMath::IsNearlyEqual(MurimHeroSettingLimits::MaxDistanceScale,
	                                       static_cast<float>(FMurimHeroCameraConfig{}.MaxDistanceScale)));
	int32 Broadcasts = 0;
	const FDelegateHandle Handle = Settings->OnSettingsChanged().AddLambda([&Broadcasts]() { ++Broadcasts; });
	Modal->SetHeroFovDeg(200.0f);
	Test.TestEqual(TEXT("T-ENG-11 Field of view stops at 95"), Modal->GetHeroFovReadoutText(), FString(TEXT("95\u00B0")));
	Modal->SetHeroFovDeg(85.0f);
	Modal->SetHeroDistanceScale(1.2f);
	Modal->SetHeroRecenter(true);
	Modal->SetHeroLeftShoulder(true);
	Modal->SetHeroMotionBlur(false);
	Modal->SetHeroSprintToggle(true);
	Settings->OnSettingsChanged().Remove(Handle);
	Test.TestEqual(TEXT("T-ENG-11 Every hero change is announced"), Broadcasts, 7);
	Test.TestEqual(TEXT("T-ENG-11 Distance readout"), Modal->GetHeroDistanceReadoutText(), FString(TEXT("4.20 m")));

	const FMurimHeroCameraOptions Live = UMurimUserSettings::GetHeroCameraOptions();
	Test.TestTrue(TEXT("T-ENG-11 Hero choices apply at once"),
	              Live.FovDeg == 85.0 && FMath::IsNearlyEqual(Live.DistanceScale, 1.2, 1e-4) && Live.bRecenter &&
	                  Live.bLeftShoulder && !Live.bMotionBlur && Settings->IsSprintToggleEnabled());
	UMurimUserSettings* Reader = NewObject<UMurimUserSettings>();
	Reader->LoadFromConfig(TempIni);
	const FMurimHeroUserSettings Saved = Reader->GetHeroUserSettings();
	Test.TestTrue(TEXT("T-ENG-11 Hero choices are saved"),
	              Saved.FovDeg == 85.0f && FMath::IsNearlyEqual(Saved.DistanceScale, 1.2f, 1e-4f) && Saved.bRecenter &&
	                  Saved.bLeftShoulder && !Saved.bMotionBlur && Saved.bSprintToggle);
	for (const UWidget* Widget : Modal->GetHeroSettingWidgets())
	{
		Test.TestNotNull(TEXT("T-ENG-11 Hero row widget"), Widget);
	}
	Settings->SetHeroUserSettings(FMurimHeroUserSettings{}, TempIni);
}
} // namespace

// T-ENG-11: Settings modal (4 tabs, 5 presets, 3 Camera prefs, Controls Ref, Esc back), Pass Time modal, Reticle, and 5
// ART-014 states.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimSettingsPassTimeAndStatesT11Test,
                                 "MurimGame.UI.T_ENG_11_SettingsPassTimeAndStates", GMurimUiTestFlags)

bool FMurimSettingsPassTimeAndStatesT11Test::RunTest(const FString& Parameters)
{
	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_11_Settings.ini"));
	IFileManager::Get().Delete(*TempIni, false, true);

	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	Settings->ApplyDisplaySettings(EMurimWindowModeOption::BorderlessWindowed, 1920, 1080, true, TempIni);
	Settings->SetCameraSettingsImmediate(1.0f, false, 600.0f, TempIni);

	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-11 Test rig initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	UMurimSettingsModalWidget* Modal = Setup.UI->GetSettingsModalWidget();
	UMurimPassTimeModalWidget* PassTime = Setup.UI->GetPassTimeModalWidget();
	UMurimReticlePromptWidget* Reticle = Setup.UI->GetReticlePromptWidget();
	TestNotNull(TEXT("T-ENG-11 SettingsModalWidget exists"), Modal);
	TestNotNull(TEXT("T-ENG-11 PassTimeModalWidget exists"), PassTime);
	TestNotNull(TEXT("T-ENG-11 ReticlePromptWidget exists"), Reticle);
	if (!Modal || !PassTime || !Reticle)
	{
		return false;
	}
	Modal->SetConfigIniOverride(TempIni);

	// 1. Settings rules
	Setup.UI->GetTitleScreenWidget()->ClickSettings();
	TestFalse(TEXT("T-ENG-11 Apply disabled initially"), Modal->IsApplyButtonEnabled());
	TestFalse(TEXT("T-ENG-11 Resolution disabled in Borderless"), Modal->IsResolutionDropdownEnabled());
	Modal->SetPendingWindowMode(EMurimWindowModeOption::Windowed);
	TestTrue(TEXT("T-ENG-11 Resolution enabled in Windowed"), Modal->IsResolutionDropdownEnabled());

	Modal->SelectTab(EMurimSettingsTab::Graphics);
	Modal->SetPendingGraphicsPreset(EMurimGraphicsQualityPreset::Low);
	Modal->ClickApplyDisplay();
	TestEqual(TEXT("T-ENG-11 Applied Low preset"), static_cast<uint8>(Settings->GetGraphicsQualityPreset()),
	          static_cast<uint8>(EMurimGraphicsQualityPreset::Low));

	Modal->SelectTab(EMurimSettingsTab::Camera);
	Modal->SetMouseLookSensitivity(1.85f);
	Modal->SetInvertLookY(true);
	Modal->SetBaseFlightSpeedCmPerSec(1200.0f);
	TestTrue(TEXT("T-ENG-11 Sensitivity applied immediately"),
	         FMath::IsNearlyEqual(Settings->GetMouseLookSensitivity(), 1.85f, 1e-3f));
	TestTrue(TEXT("T-ENG-11 InvertLookY applied immediately"), Settings->IsInvertLookYEnabled());
	TestTrue(TEXT("T-ENG-11 BaseFlightSpeed applied immediately"),
	         FMath::IsNearlyEqual(Settings->GetBaseFlightSpeedCmPerSec(), 1200.0f, 0.1f));

	Settings->SetHeroUserSettings(FMurimHeroUserSettings{}, TempIni);
	VerifyHeroCameraRowsT11(*this, Modal, TempIni);
	TestTrue(TEXT("T-ENG-11 Hero rows leave the shared camera settings alone"),
	         FMath::IsNearlyEqual(Settings->GetBaseFlightSpeedCmPerSec(), 1200.0f, 0.1f) &&
	             Settings->IsInvertLookYEnabled());

	Modal->SelectTab(EMurimSettingsTab::ControlsReference);
	TestEqual(TEXT("T-ENG-11 Controls Reference has 12 rows"), Modal->GetControlsReferenceRowCount(), 12);

	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-11 Esc returns Settings -> TitleScreen"), static_cast<uint8>(Setup.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::TitleScreen));

	// 2. Pass Time Modal + 0.50s ink fade + ART-029 8C centered broad phase ring
	Setup.GM->StartNewSession();
	const int32 StartTick = Setup.TW->GetTickInDay();
	Setup.GM->OpenPassTimeModal();
	if (const USizeBox* PassDialSizer =
	        PassTime->WidgetTree ? Cast<USizeBox>(PassTime->WidgetTree->FindWidget(TEXT("PassTimeDialSizer")))
	                             : nullptr)
	{
		TestTrue(TEXT("T-ENG-11 ART-029 8C broad PassTimeDial >= 160 px"),
		         PassDialSizer->GetWidthOverride() >= 160.0f && PassDialSizer->GetHeightOverride() >= 160.0f);
		const UVerticalBoxSlot* DialVSlot = Cast<UVerticalBoxSlot>(PassDialSizer->Slot);
		TestTrue(TEXT("T-ENG-11 ART-029 8C PassTimeDial centered above hour selector"),
		         DialVSlot && DialVSlot->GetHorizontalAlignment() == HAlign_Center);
	}
	else
	{
		AddError(TEXT("T-ENG-11 Missing PassTimeDialSizer in PassTimeModalWidget"));
	}
	if (const UTextBlock* DialPhaseTxt =
	        PassTime->WidgetTree ? Cast<UTextBlock>(PassTime->WidgetTree->FindWidget(TEXT("PassTimeDialPhaseLabel")))
	                             : nullptr)
	{
		TestEqual(TEXT("T-ENG-11 PassTimeDialPhaseLabel shows Day at 08:00"), DialPhaseTxt->GetText().ToString(),
		          FString(TEXT("Day")));
	}
	PassTime->SelectCustomHours(26); // Clamps cleanly to 24
	TestEqual(TEXT("T-ENG-11 Custom hours clamp <= 24"), PassTime->GetSelectedCustomHours(), 24);
	PassTime->SelectPreset(EMurimPassTimePreset::NextDusk);
	PassTime->ClickConfirm();
	TestTrue(TEXT("T-ENG-11 Ink fade started"), Setup.UI->IsPassTimeFadeActive());
	Setup.UI->Tick(0.25f); // Complete fadeOut -> Commit
	Setup.UI->Tick(0.30f); // Complete fadeIn -> Idle
	TestFalse(TEXT("T-ENG-11 Ink fade completed"), Setup.UI->IsPassTimeFadeActive());
	TestEqual(TEXT("T-ENG-11 NextDusk jumped to 32400"), Setup.TW->GetTickInDay(), 32400);
	TestTrue(TEXT("T-ENG-11 Jumped forward past initial tick"), Setup.TW->GetTickInDay() > StartTick);

	// 3. Reticle Idle vs Targeted state & PassTime multi-preset preview states
#if !UE_BUILD_SHIPPING
	PassTime->SetPlaytestControlPreviewState(EMurimControlType::PassTimePreset, EMurimControlState::Hover);
	PassTime->SetPlaytestControlPreviewState(EMurimControlType::PassTimePreset, EMurimControlState::Idle);
#endif
	FMurimDoorTargetInfo TargetInfo;
	TargetInfo.bHasTarget = true;
	TargetInfo.DoorId = TEXT("Door_Test");
	TargetInfo.PromptVerb = TEXT("Open Door");
	Reticle->SetDoorTargetInfo(TargetInfo);
	TestEqual(TEXT("T-ENG-11 Targeted reticle prompt text"), Reticle->GetPromptText(), FString(TEXT("[E] Open Door")));
	TestEqual(TEXT("T-ENG-11 Targeted reticle path"), Reticle->GetReticleTexturePath(),
	          Setup.UI->GetStyleHelper()->GetTheme().ReticleTargetPath);
#if !UE_BUILD_SHIPPING
	{
		FMurimPlaytestStep DoorPromptStep;
		DoorPromptStep.Op = TEXT("assert_ui");
		DoorPromptStep.Target = TEXT("door_prompt_visible");
		DoorPromptStep.bFlag = true;
		TestTrue(TEXT("T-ENG-11 assert_ui door_prompt_visible=true when targeted"),
		         Setup.UI->HandlePlaytestAssertUi(DoorPromptStep));

		FMurimPlaytestStep InteractPromptStep;
		InteractPromptStep.Op = TEXT("assert_ui");
		InteractPromptStep.Target = TEXT("interact_prompt_visible");
		InteractPromptStep.bFlag = true;
		TestTrue(TEXT("T-ENG-11 assert_ui interact_prompt_visible=true when targeted"),
		         Setup.UI->HandlePlaytestAssertUi(InteractPromptStep));
		InteractPromptStep.bFlag = false;
		TestFalse(TEXT("T-ENG-11 assert_ui interact_prompt_visible=false rejected when targeted"),
		          Setup.UI->HandlePlaytestAssertUi(InteractPromptStep));

		Reticle->SetDoorTargetInfo(FMurimDoorTargetInfo{});
		TestTrue(TEXT("T-ENG-11 assert_ui interact_prompt_visible=false when cleared"),
		         Setup.UI->HandlePlaytestAssertUi(InteractPromptStep));
	}
#endif

	// Restore defaults
	Settings->ApplyDisplayAndGraphicsSettings(FMurimDisplayGraphicsSettings{}, TempIni);
	Settings->SetCameraSettingsImmediate(1.0f, false, 600.0f, TempIni);
	IFileManager::Get().Delete(*TempIni, false, true);
	return !HasAnyErrors();
}

// T-ENG-18: Multi-aspect Slate arranged layout (1280x720..3440x1440) + 5-tier scalability + contrast check.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGraphicsAndUiAspectsT18Test,
                                 "MurimGame.UI.T_ENG_18_MultiAspectLayoutAndScalability", GMurimUiTestFlags)

bool FMurimGraphicsAndUiAspectsT18Test::RunTest(const FString& Parameters)
{
	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_18_Settings.ini"));
	IFileManager::Get().Delete(*TempIni, false, true);

	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-18 Test rig initialized"), Setup.Init());
	if (!Setup.UI || !Setup.GM || !Setup.PC || !Setup.GhostCamera)
	{
		return false;
	}

	VerifyScalabilityAndCvarsT18(*this, TempIni);
	VerifyDropdownAndContrastT18(*this, Setup.UI->GetSettingsModalWidget(), Setup.UI->GetStyleHelper());
	VerifyMultiAspectBoundsT18(*this, Setup);

	UMurimUserSettings::Get()->ApplyDisplayAndGraphicsSettings(FMurimDisplayGraphicsSettings{}, TempIni);
	IFileManager::Get().Delete(*TempIni, false, true);
	return !HasAnyErrors();
}

#if !UE_BUILD_SHIPPING
// Renders Tier 2 UI fallback layout sheet across 1280x720, 2560x1440, and 3440x1440 to
// Saved/Previews/UI/v020-ui-layout-fallback.png.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRenderUiPreviewSheetTest, "MurimTools.RenderUiPreviewSheet",
                                 GMurimUiTestFlags | EAutomationTestFlags::NonNullRHI)

bool FMurimRenderUiPreviewSheetTest::RunTest(const FString& Parameters)
{
	if (!FApp::CanEverRender())
	{
		AddInfo(TEXT("Skipping RenderUiPreviewSheet because FApp::CanEverRender() is false (-nullrhi)."));
		return true;
	}
	FMurimUiTestRig Setup;
	if (!Setup.Init() || !Setup.UI || !Setup.GM)
	{
		return false;
	}

	UMurimTitleScreenWidget* Title = Setup.UI->GetTitleScreenWidget();
	UMurimHudBarWidget* HudBar = Setup.UI->GetHudBarWidget();
	UMurimCompassWidget* Compass = Setup.UI->GetCompassWidget();
	UMurimReticlePromptWidget* Reticle = Setup.UI->GetReticlePromptWidget();
	UMurimPassTimeModalWidget* PassTime = Setup.UI->GetPassTimeModalWidget();
	UMurimSettingsModalWidget* Settings = Setup.UI->GetSettingsModalWidget();
	if (!Title || !HudBar || !Compass || !Reticle || !PassTime || !Settings)
	{
		return false;
	}

	const int32 SheetW = 2400;
	const int32 SheetH = 1520;
	TArray<FColor> SheetPixels;
	SheetPixels.Init(FColor(18, 17, 16, 255), SheetW * SheetH);
	const FPixelCanvas DstCanvas{SheetPixels, SheetW, SheetH};

	// Tile 1 (Top-Left, 1280x720): Title Screen + Start/Settings/Quit
	Setup.GM->ReturnToTitle();
	TArray<FColor> Tile1;
	if (!CaptureWidgetToBitmap(Title, 1280, 720, Tile1))
	{
		return false;
	}
	BlitTile(FPixelCanvas{Tile1, 1280, 720}, DstCanvas, FIntPoint(24, 24), FIntPoint(1164, 654));

	// Tile 2 (Top-Right, 2560x1440): Lean Exploration HUD + Horizontal Compass Ribbon + District + Targeted [E] Door
	// Reticle
	Setup.GM->StartNewSession();
	Compass->UpdateFromCameraAndDistrict(-90.0f, TEXT("Twin-Ford Wharves & Timber Docks"));
	FMurimDoorTargetInfo DoorInfo;
	DoorInfo.bHasTarget = true;
	DoorInfo.DoorId = TEXT("LM_BlackMarketDen_Door_01");
	DoorInfo.PromptVerb = TEXT("Open Door");
	Reticle->SetDoorTargetInfo(DoorInfo);

	TArray<FColor> HudBmp, CompBmp, RetBmp;
	if (!CaptureWidgetToBitmap(HudBar, 2560, 1440, HudBmp, FLinearColor(0.08f, 0.10f, 0.13f, 1.0f)))
	{
		return false;
	}
	if (!CaptureWidgetToBitmap(Compass, 2560, 1440, CompBmp, FLinearColor(0, 0, 0, 0)))
	{
		return false;
	}
	if (!CaptureWidgetToBitmap(Reticle, 2560, 1440, RetBmp, FLinearColor(0, 0, 0, 0)))
	{
		return false;
	}
	AlphaCompositeOver(CompBmp, HudBmp);
	AlphaCompositeOver(RetBmp, HudBmp);
	BlitTile(FPixelCanvas{HudBmp, 2560, 1440}, DstCanvas, FIntPoint(1212, 24), FIntPoint(1164, 654));

	// Tile 3 (Bottom-Left, 1280x720): Pass Time Modal
	Setup.GM->OpenPassTimeModal();
	PassTime->SelectPreset(EMurimPassTimePreset::NextDusk);
	TArray<FColor> Tile3;
	if (!CaptureWidgetToBitmap(PassTime, 1280, 720, Tile3))
	{
		return false;
	}
	BlitTile(FPixelCanvas{Tile3, 1280, 720}, DstCanvas, FIntPoint(24, 702), FIntPoint(1164, 654));

	// Tile 4 (Bottom-Right, 3440x1440): 21:9 Ultrawide Settings -> Camera (3 controls + 5-tier Graphics)
	Setup.GM->OpenSettingsModal(EMurimModalCaller::TitleScreen);
	Settings->SelectTab(EMurimSettingsTab::Camera);
	TArray<FColor> Tile4;
	if (!CaptureWidgetToBitmap(Settings, 3440, 1440, Tile4))
	{
		return false;
	}
	BlitTile(FPixelCanvas{Tile4, 3440, 1440}, DstCanvas, FIntPoint(1212, 702), FIntPoint(1164, 488));

	const FString OutPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Previews/UI/v020-ui-layout-fallback.png"));
	IFileManager::Get().MakeDirectory(*FPaths::GetPath(OutPath), true);
	TArray64<uint8> PngBytes;
	FImageUtils::PNGCompressImageArray(SheetW, SheetH, SheetPixels, PngBytes);
	TestTrue(TEXT("Preview PNG compressed non-empty"), PngBytes.Num() > 0);
	return PngBytes.Num() > 0 && FFileHelper::SaveArrayToFile(PngBytes, *OutPath);
}
#endif
