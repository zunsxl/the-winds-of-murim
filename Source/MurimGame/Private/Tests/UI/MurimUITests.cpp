#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/ScrollBox.h"
#include "Components/TextBlock.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Fonts/FontCache.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/WorldSettings.h"
#include "Layout/ArrangedChildren.h"
#include "Layout/ArrangedWidget.h"
#include "Layout/Geometry.h"
#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"
#include "Misc/ScopeExit.h"
#include "Rendering/SlateRenderer.h"
#include "Shell/MurimShellSubsystem.h"
#include "Sim/MurimSimTypes.h"
#include "UI/MurimClockPanel.h"
#include "UI/MurimEscMenu.h"
#include "UI/MurimKeyReference.h"
#include "UI/MurimLoadingScreen.h"
#include "UI/MurimUIHelpers.h"
#include "UObject/StrongObjectPtr.h"
#include "Widgets/SWidget.h"
#include "World/MurimWorldSubsystem.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
constexpr EAutomationTestFlags UiTestFlags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter;

UWorld* CreateIsolatedUiTestWorld(const TCHAR* WorldName, UGameInstance* OptionalGI = nullptr)
{
    if (!GEngine)
    {
        return nullptr;
    }
    UWorld* TestWorld = UWorld::CreateWorld(EWorldType::Game, false, WorldName);
    if (!TestWorld)
    {
        return nullptr;
    }

    FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
    WorldContext.SetCurrentWorld(TestWorld);
    if (OptionalGI)
    {
        WorldContext.OwningGameInstance = OptionalGI;
        TestWorld->SetGameInstance(OptionalGI);
        OptionalGI->Init();
    }

    const FURL EmptyUrl;
    TestWorld->InitializeActorsForPlay(EmptyUrl);
    if (AWorldSettings* Settings = TestWorld->GetWorldSettings())
    {
        Settings->NotifyBeginPlay();
        Settings->NotifyMatchStarted();
    }
    TestWorld->BeginPlay();
    return TestWorld;
}

void CollectWidgetRectsRecursive(const TSharedRef<SWidget>& Widget, const FGeometry& Geometry,
                                 TMap<const SWidget*, FSlateRect>& OutRects)
{
    OutRects.Add(&Widget.Get(), Geometry.GetLayoutBoundingRect());

    FArrangedChildren Arranged(EVisibility::All);
    Widget->ArrangeChildren(Geometry, Arranged);
    for (int32 Idx = 0; Idx < Arranged.Num(); ++Idx)
    {
        const FArrangedWidget& Child = Arranged[Idx];
        CollectWidgetRectsRecursive(Child.Widget, Child.Geometry, OutRects);
    }
}

bool LayoutWidgetAtResolution(UUserWidget* Widget, const FVector2D& ViewportSize,
                              TMap<const SWidget*, FSlateRect>& OutRects)
{
    if (!Widget)
    {
        return false;
    }
    const float Scale = static_cast<float>(ViewportSize.Y / 1080.0);
    TSharedRef<SWidget> SlateRoot = Widget->TakeWidget();
    SlateRoot->SlatePrepass(Scale);
    const FGeometry RootGeom = FGeometry::MakeRoot(ViewportSize / Scale, FSlateLayoutTransform(Scale));
    OutRects.Reset();
    CollectWidgetRectsRecursive(SlateRoot, RootGeom, OutRects);
    return true;
}

bool FindWidgetRect(const UWidget* Widget, const TMap<const SWidget*, FSlateRect>& Rects, FSlateRect& OutRect)
{
    if (!Widget)
    {
        return false;
    }
    TSharedPtr<SWidget> Cached = Widget->GetCachedWidget();
    if (!Cached.IsValid())
    {
        return false;
    }
    if (const FSlateRect* Found = Rects.Find(Cached.Get()))
    {
        OutRect = *Found;
        return true;
    }
    return false;
}

bool RectContainsWithTolerance(const FSlateRect& Outer, const FSlateRect& Inner, float Tolerance = 1.5f)
{
    return Inner.Left >= Outer.Left - Tolerance && Inner.Top >= Outer.Top - Tolerance &&
           Inner.Right <= Outer.Right + Tolerance && Inner.Bottom <= Outer.Bottom + Tolerance;
}

bool RectsStrictlyOverlap(const FSlateRect& A, const FSlateRect& B, float Tolerance = 0.5f)
{
    return (A.Left < B.Right - Tolerance) && (A.Right > B.Left + Tolerance) && (A.Top < B.Bottom - Tolerance) &&
           (A.Bottom > B.Top + Tolerance);
}
} // namespace

// T-ENG-11: Clock panel text formatting, selection priority, zero sounds, weather switch, dial math, and clicks.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameUIClockPanelTest, "Murim.Game.UI.T_ENG_11_ClockPanel", UiTestFlags)

bool FMurimGameUIClockPanelTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    UWorld* TestWorld = CreateIsolatedUiTestWorld(TEXT("MurimClockPanelTestWorld"));
    TestNotNull(TEXT("T-ENG-11 created isolated test world"), TestWorld);
    if (!TestWorld)
    {
        return false;
    }

    ON_SCOPE_EXIT
    {
        if (TestWorld && GEngine)
        {
            TestWorld->BeginTearingDown();
            GEngine->DestroyWorldContext(TestWorld);
            TestWorld->DestroyWorld(false);
        }
    };

    UMurimWorldSubsystem* WorldSub = TestWorld->GetSubsystem<UMurimWorldSubsystem>();
    TestNotNull(TEXT("T-ENG-11 world subsystem valid"), WorldSub);
    if (!WorldSub)
    {
        return false;
    }
    WorldSub->SetHold(Murim::EHold::Loading, false);

    UMurimClockPanel* ClockPanel = CreateWidget<UMurimClockPanel>(TestWorld);
    TestNotNull(TEXT("T-ENG-11 created UMurimClockPanel"), ClockPanel);
    if (!ClockPanel)
    {
        return false;
    }
    ClockPanel->TakeWidget();
    ClockPanel->NativeConstruct();
    ClockPanel->BindToWorldSubsystem(WorldSub);

    ON_SCOPE_EXIT
    {
        if (ClockPanel)
        {
            ClockPanel->NativeDestruct();
        }
    };

    // 1. Date text for three dates matches §3.7 format with U+00B7 separator.
    TestEqual(TEXT("T-ENG-11 initial date string"), ClockPanel->GetDateString(),
              FString(TEXT("Year 1 \u00B7 Spring \u00B7 Day 1")));

    TestTrue(TEXT("T-ENG-11 DevSetTime Summer Day 4"), WorldSub->DevSetTime(1, Murim::ESeason::Summer, 4, 5000));
    TestEqual(TEXT("T-ENG-11 Summer date string"), ClockPanel->GetDateString(),
              FString(TEXT("Year 1 \u00B7 Summer \u00B7 Day 4")));

    TestTrue(TEXT("T-ENG-11 DevSetTime Year 999999 Autumn Day 6"),
             WorldSub->DevSetTime(999999, Murim::ESeason::Autumn, 6, 12000));
    TestEqual(TEXT("T-ENG-11 large year date string"), ClockPanel->GetDateString(),
              FString(TEXT("Year 999999 \u00B7 Autumn \u00B7 Day 6")));

    // 2. All six state strings + Menu hold + selected button styles and zero sounds.
    WorldSub->SelectSpeed(Murim::EClockSpeed::Ordinary);
    TestEqual(TEXT("T-ENG-11 state Ordinary"), ClockPanel->GetStateString(), FString(TEXT("Ordinary")));
    TestTrue(TEXT("T-ENG-11 Ordinary selected"), ClockPanel->IsButtonSelected(EMurimClockButton::Ordinary));
    TestFalse(TEXT("T-ENG-11 Pause unselected"), ClockPanel->IsButtonSelected(EMurimClockButton::Pause));

    WorldSub->SelectSpeed(Murim::EClockSpeed::Fast);
    TestEqual(TEXT("T-ENG-11 state Fast"), ClockPanel->GetStateString(), FString(TEXT("Fast")));
    TestTrue(TEXT("T-ENG-11 Fast selected"), ClockPanel->IsButtonSelected(EMurimClockButton::Fast));

    WorldSub->SelectSpeed(Murim::EClockSpeed::Fastest);
    TestEqual(TEXT("T-ENG-11 state Fastest"), ClockPanel->GetStateString(), FString(TEXT("Fastest")));
    TestTrue(TEXT("T-ENG-11 Fastest selected"), ClockPanel->IsButtonSelected(EMurimClockButton::Fastest));

    WorldSub->TogglePause();
    TestEqual(TEXT("T-ENG-11 state Paused Fastest"), ClockPanel->GetStateString(),
              FString(TEXT("Paused \u00B7 Fastest")));
    TestTrue(TEXT("T-ENG-11 Pause selected when paused"), ClockPanel->IsButtonSelected(EMurimClockButton::Pause));
    TestFalse(TEXT("T-ENG-11 Fastest unselected when paused"),
              ClockPanel->IsButtonSelected(EMurimClockButton::Fastest));

    WorldSub->SelectSpeed(Murim::EClockSpeed::Ordinary);
    WorldSub->TogglePause();
    TestEqual(TEXT("T-ENG-11 state Paused Ordinary"), ClockPanel->GetStateString(),
              FString(TEXT("Paused \u00B7 Ordinary")));

    WorldSub->SelectSpeed(Murim::EClockSpeed::Fast);
    WorldSub->TogglePause();
    TestEqual(TEXT("T-ENG-11 state Paused Fast"), ClockPanel->GetStateString(), FString(TEXT("Paused \u00B7 Fast")));

    // Resume Fast, then apply Menu hold -> must read Paused · Fast and select Pause only.
    WorldSub->TogglePause();
    WorldSub->SetHold(Murim::EHold::Menu, true);
    TestEqual(TEXT("T-ENG-11 state under Menu hold"), ClockPanel->GetStateString(),
              FString(TEXT("Paused \u00B7 Fast")));
    TestTrue(TEXT("T-ENG-11 Pause selected under Menu hold"), ClockPanel->IsButtonSelected(EMurimClockButton::Pause));
    TestFalse(TEXT("T-ENG-11 Fast unselected under Menu hold"), ClockPanel->IsButtonSelected(EMurimClockButton::Fast));
    WorldSub->SetHold(Murim::EHold::Menu, false);
    TestEqual(TEXT("T-ENG-11 state restored after Menu hold"), ClockPanel->GetStateString(), FString(TEXT("Fast")));

    // Verify selected priority over hover, bold vs regular font, and zero sounds on all 4 buttons.
    const EMurimClockButton AllBtns[] = {EMurimClockButton::Pause, EMurimClockButton::Ordinary, EMurimClockButton::Fast,
                                         EMurimClockButton::Fastest};
    for (EMurimClockButton BtnKind : AllBtns)
    {
        const UButton* Btn = ClockPanel->GetClockButton(BtnKind);
        const UTextBlock* Lbl = ClockPanel->GetClockButtonLabel(BtnKind);
        TestNotNull(TEXT("T-ENG-11 button non-null"), Btn);
        TestNotNull(TEXT("T-ENG-11 button label non-null"), Lbl);
        if (Btn && Lbl)
        {
            TestFalse(TEXT("T-ENG-11 button non-focusable"), Btn->GetIsFocusable());
            TestNull(TEXT("T-ENG-11 button pressed sound empty"),
                     Btn->GetStyle().PressedSlateSound.GetResourceObject());
            TestNull(TEXT("T-ENG-11 button hovered sound empty"),
                     Btn->GetStyle().HoveredSlateSound.GetResourceObject());
            const bool bSelected = ClockPanel->IsButtonSelected(BtnKind);
            TestTrue(TEXT("T-ENG-11 label weight matches selection"),
                     Lbl->GetFont().TypefaceFontName == (bSelected ? FName(TEXT("Bold")) : FName(TEXT("Regular"))));
            if (bSelected)
            {
                TestTrue(TEXT("T-ENG-11 selected Hovered matches Normal"),
                         Btn->GetStyle().Hovered == Btn->GetStyle().Normal);
            }
        }
    }

    // 3. Weather word switches on the first tick of a new spell.
    const int32 SeasonTicks = WorldSub->GetClockConfig().DaysPerSeason * Murim::TicksPerDay;
    const TPair<Murim::EWeather, int32> WinterSpells[] = {
        TPair<Murim::EWeather, int32>(Murim::EWeather::Clear, 25000),
        TPair<Murim::EWeather, int32>(Murim::EWeather::Rain, 25000),
        TPair<Murim::EWeather, int32>(Murim::EWeather::Overcast, 25000),
        TPair<Murim::EWeather, int32>(Murim::EWeather::Mist, 25000),
        TPair<Murim::EWeather, int32>(Murim::EWeather::Snow, SeasonTicks - 100000),
    };
    WorldSub->SelectSpeed(Murim::EClockSpeed::Ordinary);
    WorldSub->DevSetTime(1, Murim::ESeason::Winter, 2, 995);
    WorldSub->DevSetSeasonSpells(Murim::ESeason::Winter, WinterSpells, Murim::EWeather::Clear);
    TestEqual(TEXT("T-ENG-11 weather before spell boundary"), ClockPanel->GetWeatherString(), FString(TEXT("Clear")));
    WorldSub->Tick(0.1f); // +10 ticks -> crosses 25000 into Rain
    TestEqual(TEXT("T-ENG-11 weather switches immediately on first tick of Rain"), ClockPanel->GetWeatherString(),
              FString(TEXT("Rain")));
    WorldSub->DevSetTime(1, Murim::ESeason::Winter, 3, 2000);
    WorldSub->DevSetSeasonSpells(Murim::ESeason::Winter, WinterSpells, Murim::EWeather::Clear);
    TestEqual(TEXT("T-ENG-11 weather Overcast"), ClockPanel->GetWeatherString(), FString(TEXT("Overcast")));
    WorldSub->DevSetTime(1, Murim::ESeason::Winter, 4, 3000);
    WorldSub->DevSetSeasonSpells(Murim::ESeason::Winter, WinterSpells, Murim::EWeather::Clear);
    TestEqual(TEXT("T-ENG-11 weather Mist"), ClockPanel->GetWeatherString(), FString(TEXT("Mist")));
    WorldSub->DevSetTime(1, Murim::ESeason::Winter, 5, 4000);
    WorldSub->DevSetSeasonSpells(Murim::ESeason::Winter, WinterSpells, Murim::EWeather::Clear);
    TestEqual(TEXT("T-ENG-11 weather Snow"), ClockPanel->GetWeatherString(), FString(TEXT("Snow")));

    // 4. Dial marker sun/moon visibility and exact semicircle angle math.
    const FGeometry DummyGeom;
    WorldSub->DevSetTime(1, Murim::ESeason::Spring, 1, 0);
    ClockPanel->NativeTick(DummyGeom, 1.0f / 60.0f);
    TestTrue(TEXT("T-ENG-11 sun visible at tick 0"), ClockPanel->IsSunMarkerVisible());
    TestFalse(TEXT("T-ENG-11 moon hidden at tick 0"), ClockPanel->IsMoonMarkerVisible());
    TestTrue(TEXT("T-ENG-11 sun at east horizon (14, 58)"),
             ClockPanel->GetDialMarkerPosition().Equals(FVector2D(14.0, 58.0), 0.1));

    WorldSub->DevSetTime(1, Murim::ESeason::Spring, 1, 8000);
    ClockPanel->NativeTick(DummyGeom, 1.0f / 60.0f);
    TestTrue(TEXT("T-ENG-11 sun at zenith (44, 28)"),
             ClockPanel->GetDialMarkerPosition().Equals(FVector2D(44.0, 28.0), 0.1));

    WorldSub->DevSetTime(1, Murim::ESeason::Spring, 1, 15999);
    ClockPanel->NativeTick(DummyGeom, 1.0f / 60.0f);
    TestTrue(TEXT("T-ENG-11 sun still visible at 15999"), ClockPanel->IsSunMarkerVisible());

    WorldSub->DevSetTime(1, Murim::ESeason::Spring, 1, 16000);
    ClockPanel->NativeTick(DummyGeom, 1.0f / 60.0f);
    TestFalse(TEXT("T-ENG-11 sun hidden at 16000"), ClockPanel->IsSunMarkerVisible());
    TestTrue(TEXT("T-ENG-11 moon visible at 16000"), ClockPanel->IsMoonMarkerVisible());
    TestTrue(TEXT("T-ENG-11 moon at east horizon (14, 58)"),
             ClockPanel->GetDialMarkerPosition().Equals(FVector2D(14.0, 58.0), 0.1));

    WorldSub->DevSetTime(1, Murim::ESeason::Spring, 1, 20000);
    ClockPanel->NativeTick(DummyGeom, 1.0f / 60.0f);
    TestTrue(TEXT("T-ENG-11 moon at zenith (44, 28)"),
             ClockPanel->GetDialMarkerPosition().Equals(FVector2D(44.0, 28.0), 0.1));

    // 5. Button click handlers drive subsystem.
    ClockPanel->HandlePauseClicked();
    TestFalse(TEXT("T-ENG-11 HandlePauseClicked pauses"), WorldSub->IsRunning());
    ClockPanel->HandleFastClicked();
    TestTrue(TEXT("T-ENG-11 HandleFastClicked resumes"), WorldSub->IsRunning());
    TestEqual(TEXT("T-ENG-11 HandleFastClicked selects Fast"), static_cast<uint8>(WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Fast));
    ClockPanel->HandleFastestClicked();
    TestEqual(TEXT("T-ENG-11 HandleFastestClicked selects Fastest"), static_cast<uint8>(WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Fastest));
    ClockPanel->HandleOrdinaryClicked();
    TestEqual(TEXT("T-ENG-11 HandleOrdinaryClicked selects Ordinary"), static_cast<uint8>(WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Ordinary));

    return true;
}

// T-ENG-13: Key-reference table order, non-overlapping layout at 1080p/1440p, no scroll box, F1/Esc, and font checks.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameUIPanelLayoutAndKeyRefTest, "Murim.Game.UI.T_ENG_13_PanelLayoutAndKeyRef",
                                 UiTestFlags)

bool FMurimGameUIPanelLayoutAndKeyRefTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    if (!GEngine)
    {
        return false;
    }

    TStrongObjectPtr<UGameInstance> TestGI(NewObject<UGameInstance>(GEngine));
    UWorld* TestWorld = CreateIsolatedUiTestWorld(TEXT("MurimPanelLayoutTestWorld"), TestGI.Get());
    TestNotNull(TEXT("T-ENG-13 created isolated test world"), TestWorld);
    if (!TestWorld)
    {
        return false;
    }

    ON_SCOPE_EXIT
    {
        TestGI->Shutdown();
        if (TestWorld && GEngine)
        {
            TestWorld->BeginTearingDown();
            GEngine->DestroyWorldContext(TestWorld);
            TestWorld->DestroyWorld(false);
        }
    };

    UMurimWorldSubsystem* WorldSub = TestWorld->GetSubsystem<UMurimWorldSubsystem>();
    UMurimShellSubsystem* ShellSub = TestGI->GetSubsystem<UMurimShellSubsystem>();
    TestNotNull(TEXT("T-ENG-13 WorldSubsystem valid"), WorldSub);
    TestNotNull(TEXT("T-ENG-13 ShellSubsystem valid"), ShellSub);
    if (!WorldSub || !ShellSub)
    {
        return false;
    }

    ShellSub->BindRevealedWorldForTest(TestWorld);
    WorldSub->DevSetTime(999999, Murim::ESeason::Autumn, 6, 6000);

    // Toggle KeyReference with F1 (HandleKeyReferenceRequested): opens with NO hold; Esc closes without Menu.
    ShellSub->HandleKeyReferenceRequested();
    TestTrue(TEXT("T-ENG-13 F1 opens KeyReference"), ShellSub->IsKeyReferenceVisible());
    TestEqual(TEXT("T-ENG-13 opening KeyReference sets no hold"), static_cast<uint8>(WorldSub->GetHolds()),
              static_cast<uint8>(Murim::EHold::None));
    TestTrue(TEXT("T-ENG-13 sim remains running"), WorldSub->IsRunning());

    ShellSub->HandleMenuRequested();
    TestFalse(TEXT("T-ENG-13 Esc closes KeyReference"), ShellSub->IsKeyReferenceVisible());
    TestFalse(TEXT("T-ENG-13 Esc did not open EscMenu"), ShellSub->IsEscMenuVisible());

    ShellSub->HandleKeyReferenceRequested();
    TestTrue(TEXT("T-ENG-13 F1 toggles KeyReference open again"), ShellSub->IsKeyReferenceVisible());
    ShellSub->HandleKeyReferenceRequested();
    TestFalse(TEXT("T-ENG-13 F1 toggles KeyReference closed"), ShellSub->IsKeyReferenceVisible());

    UMurimClockPanel* ClockPanel = ShellSub->GetClockPanelWidget();
    ShellSub->HandleKeyReferenceRequested();
    UMurimKeyReference* KeyRef = ShellSub->GetKeyReferenceWidget();
    UMurimEscMenu* EscMenu = CreateWidget<UMurimEscMenu>(TestWorld);
    TestNotNull(TEXT("T-ENG-13 ClockPanel valid"), ClockPanel);
    TestNotNull(TEXT("T-ENG-13 KeyReference valid"), KeyRef);
    TestNotNull(TEXT("T-ENG-13 EscMenu valid"), EscMenu);
    if (!ClockPanel || !KeyRef || !EscMenu)
    {
        return false;
    }
    TSharedPtr<SWidget> ClockSlate = ClockPanel->TakeWidget();
    ClockPanel->NativeConstruct();
    TSharedPtr<SWidget> KeyRefSlate = KeyRef->TakeWidget();
    KeyRef->NativeConstruct();
    TSharedPtr<SWidget> EscMenuSlate = EscMenu->TakeWidget();
    EscMenu->NativeConstruct();
    ON_SCOPE_EXIT
    {
        EscMenuSlate.Reset();
        KeyRefSlate.Reset();
        ClockSlate.Reset();
    };

    // Check no UScrollBox in KeyReference WidgetTree.
    bool bHasScrollBox = false;
    if (KeyRef->WidgetTree)
    {
        KeyRef->WidgetTree->ForEachWidget(
            [&bHasScrollBox](UWidget* Widget)
            {
                if (Cast<UScrollBox>(Widget))
                {
                    bHasScrollBox = true;
                }
            });
    }
    TestFalse(TEXT("T-ENG-13 KeyReference has no UScrollBox"), bHasScrollBox);

    // Check headings and 16 rows match §3.8 order exactly.
    const TArray<FString>& ExpectedHeadings = UMurimKeyReference::GetHeadings();
    const TArray<FMurimKeyRefRow>& ExpectedRows = UMurimKeyReference::GetRows();
    TestEqual(TEXT("T-ENG-13 heading count == 3"), ExpectedHeadings.Num(), 3);
    TestEqual(TEXT("T-ENG-13 row count == 16"), ExpectedRows.Num(), 16);

    const TArray<UTextBlock*> BuiltHeadings = KeyRef->GetBuiltHeadingBlocks();
    const TArray<UTextBlock*> BuiltInputs = KeyRef->GetBuiltInputLabelBlocks();
    const TArray<UTextBlock*> BuiltDescs = KeyRef->GetBuiltDescriptionBlocks();
    TestEqual(TEXT("T-ENG-13 built heading widgets == 3"), BuiltHeadings.Num(), 3);
    TestEqual(TEXT("T-ENG-13 built input widgets == 16"), BuiltInputs.Num(), 16);
    TestEqual(TEXT("T-ENG-13 built description widgets == 16"), BuiltDescs.Num(), 16);
    for (int32 i = 0; i < FMath::Min(ExpectedHeadings.Num(), BuiltHeadings.Num()); ++i)
    {
        TestEqual(TEXT("T-ENG-13 heading order matches §3.8"), BuiltHeadings[i]->GetText().ToString(),
                  ExpectedHeadings[i]);
    }
    for (int32 i = 0; i < FMath::Min(ExpectedRows.Num(), BuiltInputs.Num()); ++i)
    {
        TestEqual(TEXT("T-ENG-13 row input matches §3.8"), BuiltInputs[i]->GetText().ToString(),
                  ExpectedRows[i].InputLabel);
        TestEqual(TEXT("T-ENG-13 row description matches §3.8"), BuiltDescs[i]->GetText().ToString(),
                  ExpectedRows[i].Description);
    }

    // Verify pre-built WidgetTree (simulating WBP_KeyReference with RootWidget + ContentCanvas) populates rows.
    {
        UMurimKeyReference* PrebuiltKeyRef = NewObject<UMurimKeyReference>(TestWorld);
        PrebuiltKeyRef->WidgetTree = NewObject<UWidgetTree>(PrebuiltKeyRef, TEXT("WidgetTree"));
        UCanvasPanel* WbpRoot =
            PrebuiltKeyRef->WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("RootCanvas"));
        PrebuiltKeyRef->WidgetTree->RootWidget = WbpRoot;
        UCanvasPanel* WbpSheet =
            PrebuiltKeyRef->WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("SheetPanel"));
        WbpRoot->AddChild(WbpSheet);
        UBorder* WbpBg =
            PrebuiltKeyRef->WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SheetBackground"));
        WbpSheet->AddChild(WbpBg);
        UCanvasPanel* WbpContent = PrebuiltKeyRef->WidgetTree->ConstructWidget<UCanvasPanel>(
            UCanvasPanel::StaticClass(), TEXT("ContentCanvas"));
        WbpSheet->AddChild(WbpContent);
        UTextBlock* Placeholder =
            PrebuiltKeyRef->WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), TEXT("Placeholder"));
        WbpContent->AddChild(Placeholder);

        PrebuiltKeyRef->NativeOnInitialized();
        PrebuiltKeyRef->TakeWidget();
        PrebuiltKeyRef->NativeConstruct();
        ON_SCOPE_EXIT
        {
            PrebuiltKeyRef->NativeDestruct();
        };

        TestEqual(TEXT("T-ENG-13 prebuilt WBP heading widgets == 3"), PrebuiltKeyRef->GetBuiltHeadingBlocks().Num(), 3);
        TestEqual(TEXT("T-ENG-13 prebuilt WBP input widgets == 16"), PrebuiltKeyRef->GetBuiltInputLabelBlocks().Num(),
                  16);
        TestEqual(TEXT("T-ENG-13 prebuilt WBP description widgets == 16"),
                  PrebuiltKeyRef->GetBuiltDescriptionBlocks().Num(), 16);
        TestEqual(TEXT("T-ENG-13 prebuilt WBP placeholder cleared (3 headings + 32 row widgets = 35)"),
                  WbpContent->GetChildrenCount(), 35);
    }

    // Check EscMenu buttons and text blocks.
    const TArray<UButton*> MenuButtons = EscMenu->GetMenuButtons();
    TestEqual(TEXT("T-ENG-13 EscMenu has exactly 2 buttons"), MenuButtons.Num(), 2);
    TestNotNull(TEXT("T-ENG-13 EscMenu Resume button"), EscMenu->GetResumeButton());
    TestNotNull(TEXT("T-ENG-13 EscMenu Quit button"), EscMenu->GetQuitButton());

    // Layout checks at 1920x1080 and 2560x1440.
    const FVector2D Resolutions[] = {FVector2D(1920.0, 1080.0), FVector2D(2560.0, 1440.0)};
    for (const FVector2D& Res : Resolutions)
    {
        TMap<const SWidget*, FSlateRect> ClockRects;
        TMap<const SWidget*, FSlateRect> KeyRefRects;
        TMap<const SWidget*, FSlateRect> MenuRects;

        TestTrue(TEXT("T-ENG-13 layout ClockPanel"), LayoutWidgetAtResolution(ClockPanel, Res, ClockRects));
        TestTrue(TEXT("T-ENG-13 layout KeyReference"), LayoutWidgetAtResolution(KeyRef, Res, KeyRefRects));
        TestTrue(TEXT("T-ENG-13 layout EscMenu"), LayoutWidgetAtResolution(EscMenu, Res, MenuRects));

        FSlateRect SlipRect;
        FSlateRect SheetRect;
        TestTrue(TEXT("T-ENG-13 ClockPanel slip rect found"),
                 FindWidgetRect(ClockPanel->GetSlipContainer(), ClockRects, SlipRect));
        TestTrue(TEXT("T-ENG-13 KeyReference sheet rect found"),
                 FindWidgetRect(KeyRef->GetSheetContainer(), KeyRefRects, SheetRect));
        TestFalse(TEXT("T-ENG-13 KeyReference does not intersect ClockPanel"),
                  RectsStrictlyOverlap(SlipRect, SheetRect));

        // ClockPanel texts & buttons contained inside slip and non-overlapping.
        for (UTextBlock* TextBlock : ClockPanel->GetAllTextBlocks())
        {
            FSlateRect TextRect;
            if (FindWidgetRect(TextBlock, ClockRects, TextRect))
            {
                TestTrue(TEXT("T-ENG-13 ClockPanel text inside slip"), RectContainsWithTolerance(SlipRect, TextRect));
            }
        }
        TArray<FSlateRect> ClockBtnRects;
        const EMurimClockButton BtnKinds[] = {EMurimClockButton::Pause, EMurimClockButton::Ordinary,
                                              EMurimClockButton::Fast, EMurimClockButton::Fastest};
        for (EMurimClockButton Kind : BtnKinds)
        {
            FSlateRect BtnRect;
            if (FindWidgetRect(ClockPanel->GetClockButton(Kind), ClockRects, BtnRect))
            {
                TestTrue(TEXT("T-ENG-13 ClockPanel button inside slip"), RectContainsWithTolerance(SlipRect, BtnRect));
                for (const FSlateRect& Prev : ClockBtnRects)
                {
                    TestFalse(TEXT("T-ENG-13 ClockPanel buttons do not overlap"), RectsStrictlyOverlap(Prev, BtnRect));
                }
                ClockBtnRects.Add(BtnRect);
            }
        }

        // KeyReference texts contained inside sheet and rows non-overlapping.
        for (UTextBlock* TextBlock : KeyRef->GetAllTextBlocks())
        {
            FSlateRect TextRect;
            if (FindWidgetRect(TextBlock, KeyRefRects, TextRect))
            {
                TestTrue(TEXT("T-ENG-13 KeyReference text inside sheet"),
                         RectContainsWithTolerance(SheetRect, TextRect));
            }
        }
        for (int32 i = 1; i < BuiltDescs.Num(); ++i)
        {
            FSlateRect PrevRect;
            FSlateRect CurRect;
            if (FindWidgetRect(BuiltDescs[i - 1], KeyRefRects, PrevRect) &&
                FindWidgetRect(BuiltDescs[i], KeyRefRects, CurRect))
            {
                TestFalse(TEXT("T-ENG-13 KeyReference rows do not overlap"), RectsStrictlyOverlap(PrevRect, CurRect));
            }
        }

        // EscMenu buttons inside sheet and non-overlapping.
        FSlateRect MenuSheetRect;
        FSlateRect ResumeRect;
        FSlateRect QuitRect;
        if (FindWidgetRect(EscMenu->GetMenuSheetWidget(), MenuRects, MenuSheetRect) &&
            FindWidgetRect(EscMenu->GetResumeButton(), MenuRects, ResumeRect) &&
            FindWidgetRect(EscMenu->GetQuitButton(), MenuRects, QuitRect))
        {
            TestTrue(TEXT("T-ENG-13 Resume button inside menu sheet"),
                     RectContainsWithTolerance(MenuSheetRect, ResumeRect));
            TestTrue(TEXT("T-ENG-13 Quit button inside menu sheet"),
                     RectContainsWithTolerance(MenuSheetRect, QuitRect));
            TestFalse(TEXT("T-ENG-13 Resume and Quit buttons do not overlap"),
                      RectsStrictlyOverlap(ResumeRect, QuitRect));
        }
    }

    // Font minimum size (18 px = 13.5 pt), F_Interface / U+00B7 glyph check, and Widget Blueprint checks.
    TArray<UTextBlock*> AllTexts;
    AllTexts.Append(ClockPanel->GetAllTextBlocks());
    AllTexts.Append(KeyRef->GetAllTextBlocks());
    AllTexts.Append(EscMenu->GetAllTextBlocks());

    UFont* InterfaceFont = MurimUI::LoadInterfaceFont();
    TestNotNull(TEXT("T-ENG-13 /Game/UI/Fonts/F_Interface loaded"), InterfaceFont);
    for (const UTextBlock* Block : AllTexts)
    {
        TestTrue(TEXT("T-ENG-13 font size >= 13.5pt (18px)"), Block->GetFont().Size >= 13.5f - 0.01f);
        if (InterfaceFont)
        {
            TestTrue(TEXT("T-ENG-13 text uses F_Interface"),
                     Block->GetFont().FontObject == static_cast<const UObject*>(InterfaceFont));
        }
    }

    const bool bSlateFontReady =
        InterfaceFont && FSlateApplication::IsInitialized() && FSlateApplication::Get().GetRenderer();
    TestTrue(TEXT("T-ENG-13 Slate renderer and F_Interface ready for U+00B7 glyph check"), bSlateFontReady);
    if (bSlateFontReady)
    {
        TSharedPtr<FSlateFontCache> FontCache = FSlateApplication::Get().GetRenderer()->GetFontCache();
        TestTrue(TEXT("T-ENG-13 FontCache valid"), FontCache.IsValid());
        if (FontCache.IsValid())
        {
            const FSlateFontInfo RegularInfo = MurimUI::MakeInterfaceFontInfo(18, false);
            const FSlateFontInfo BoldInfo = MurimUI::MakeInterfaceFontInfo(18, true);
            const FCharacterEntry RegularEntry = FontCache->GetCharacterList(RegularInfo, 1.0f)
                                                     .GetCharacter(TEXT('\u00B7'), EFontFallback::FF_NoFallback);
            const FCharacterEntry BoldEntry =
                FontCache->GetCharacterList(BoldInfo, 1.0f).GetCharacter(TEXT('\u00B7'), EFontFallback::FF_NoFallback);
            TestTrue(TEXT("T-ENG-13 F_Interface Regular has U+00B7 glyph"), RegularEntry.Valid);
            TestTrue(TEXT("T-ENG-13 F_Interface Bold has U+00B7 glyph"), BoldEntry.Valid);
        }
    }

    struct FWbpExpectation
    {
        const TCHAR* PackagePath;
        const TCHAR* ClassPath;
        UClass* ExpectedBase;
    };
    const FWbpExpectation Wbps[] = {
        {TEXT("/Game/UI/WBP_Loading"), TEXT("/Game/UI/WBP_Loading.WBP_Loading_C"), UMurimLoadingScreen::StaticClass()},
        {TEXT("/Game/UI/WBP_ClockPanel"), TEXT("/Game/UI/WBP_ClockPanel.WBP_ClockPanel_C"),
         UMurimClockPanel::StaticClass()},
        {TEXT("/Game/UI/WBP_KeyReference"), TEXT("/Game/UI/WBP_KeyReference.WBP_KeyReference_C"),
         UMurimKeyReference::StaticClass()},
        {TEXT("/Game/UI/WBP_EscMenu"), TEXT("/Game/UI/WBP_EscMenu.WBP_EscMenu_C"), UMurimEscMenu::StaticClass()},
    };
    for (const FWbpExpectation& Wbp : Wbps)
    {
        TestTrue(FString::Printf(TEXT("T-ENG-13 %s exists"), Wbp.PackagePath),
                 FPackageName::DoesPackageExist(Wbp.PackagePath));
        UClass* LoadedClass = LoadClass<UUserWidget>(nullptr, Wbp.ClassPath);
        TestNotNull(FString::Printf(TEXT("T-ENG-13 %s class loads"), Wbp.ClassPath), LoadedClass);
        if (LoadedClass)
        {
            TestTrue(FString::Printf(TEXT("T-ENG-13 %s derives from %s"), Wbp.ClassPath, *Wbp.ExpectedBase->GetName()),
                     LoadedClass->IsChildOf(Wbp.ExpectedBase));
        }
    }

    return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
