#include "Camera/MurimCameraPawn.h"
#include "Components/Button.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Framework/Application/NavigationConfig.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerInput.h"
#include "GameFramework/WorldSettings.h"
#include "HAL/FileManager.h"
#include "InputAction.h"
#include "InputCoreTypes.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "InputTriggers.h"
#include "Layout/Geometry.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "Player/MurimPlayerController.h"
#include "Shell/MurimShellSubsystem.h"
#include "Sim/MurimSimTypes.h"
#include "UI/MurimClockPanel.h"
#include "UI/MurimEscMenu.h"
#include "UI/MurimKeyReference.h"
#include "UI/MurimLoadingScreen.h"
#include "UObject/StrongObjectPtr.h"
#include "UObject/UnrealType.h"
#include "World/MurimWorldSubsystem.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
constexpr EAutomationTestFlags ShellTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter;

struct FMurimShellTestRig
{
    TStrongObjectPtr<UGameInstance> GameInstance;
    TStrongObjectPtr<UInputMappingContext> TransientImc;
    TArray<TStrongObjectPtr<UInputAction>> TransientActions;
    UWorld* World = nullptr;
    ULocalPlayer* LocalPlayer = nullptr;
    AMurimCameraPawn* Pawn = nullptr;
    AMurimPlayerController* Controller = nullptr;
    UMurimWorldSubsystem* WorldSub = nullptr;
    UMurimShellSubsystem* ShellSub = nullptr;

    ~FMurimShellTestRig()
    {
        if (GameInstance.IsValid())
        {
            GameInstance->Shutdown();
        }
        if (World && GEngine)
        {
            World->BeginTearingDown();
            GEngine->DestroyWorldContext(World);
            World->DestroyWorld(false);
        }
    }

    static void SetControllerObjectProperty(AMurimPlayerController* PC, const TCHAR* PropName, UObject* Value)
    {
        if (FObjectProperty* Prop = FindFProperty<FObjectProperty>(AMurimPlayerController::StaticClass(), PropName))
        {
            Prop->SetObjectPropertyValue_InContainer(PC, Value);
        }
    }

    static UObject* GetControllerObjectProperty(AMurimPlayerController* PC, const TCHAR* PropName)
    {
        if (FObjectProperty* Prop = FindFProperty<FObjectProperty>(AMurimPlayerController::StaticClass(), PropName))
        {
            return Prop->GetObjectPropertyValue_InContainer(PC);
        }
        return nullptr;
    }

    UInputAction* CreateTransientAction(const TCHAR* Name, EInputActionValueType ValueType, bool bPressedTrigger)
    {
        UInputAction* Action = NewObject<UInputAction>(Controller, Name);
        Action->ValueType = ValueType;
        if (bPressedTrigger)
        {
            Action->Triggers.Add(NewObject<UInputTriggerPressed>(Action));
        }
        TransientActions.Add(TStrongObjectPtr<UInputAction>(Action));
        return Action;
    }

    void EnsureEnhancedInputMappings()
    {
        if (!Controller || !LocalPlayer)
        {
            return;
        }
        if (GetControllerObjectProperty(Controller, TEXT("MappingContext")) == nullptr)
        {
            UInputMappingContext* Imc = NewObject<UInputMappingContext>(Controller, TEXT("Test_IMC_Murim"));
            TransientImc = TStrongObjectPtr<UInputMappingContext>(Imc);

            UInputAction* PanAct = CreateTransientAction(TEXT("Test_IA_Pan"), EInputActionValueType::Axis2D, false);
            UInputAction* PauseAct =
                CreateTransientAction(TEXT("Test_IA_TogglePause"), EInputActionValueType::Boolean, true);
            UInputAction* Speed1Act =
                CreateTransientAction(TEXT("Test_IA_Speed1"), EInputActionValueType::Boolean, true);
            UInputAction* Speed2Act =
                CreateTransientAction(TEXT("Test_IA_Speed2"), EInputActionValueType::Boolean, true);
            UInputAction* Speed3Act =
                CreateTransientAction(TEXT("Test_IA_Speed3"), EInputActionValueType::Boolean, true);
            UInputAction* KeyRefAct =
                CreateTransientAction(TEXT("Test_IA_KeyReference"), EInputActionValueType::Boolean, true);
            UInputAction* MenuAct = CreateTransientAction(TEXT("Test_IA_Menu"), EInputActionValueType::Boolean, true);

            UInputModifierSwizzleAxis* SwizzleYxz = NewObject<UInputModifierSwizzleAxis>(Imc);
            SwizzleYxz->Order = EInputAxisSwizzle::YXZ;
            UInputModifierNegate* NegateAll = NewObject<UInputModifierNegate>(Imc);

            Imc->MapKey(PanAct, EKeys::D);
            Imc->MapKey(PanAct, EKeys::A).Modifiers.Add(NegateAll);
            Imc->MapKey(PanAct, EKeys::W).Modifiers.Add(SwizzleYxz);
            FEnhancedActionKeyMapping& MapS = Imc->MapKey(PanAct, EKeys::S);
            MapS.Modifiers.Add(NegateAll);
            MapS.Modifiers.Add(SwizzleYxz);

            Imc->MapKey(PauseAct, EKeys::SpaceBar);
            Imc->MapKey(Speed1Act, EKeys::One);
            Imc->MapKey(Speed2Act, EKeys::Two);
            Imc->MapKey(Speed3Act, EKeys::Three);
            Imc->MapKey(KeyRefAct, EKeys::F1);
            Imc->MapKey(MenuAct, EKeys::Escape);

            SetControllerObjectProperty(Controller, TEXT("MappingContext"), Imc);
            SetControllerObjectProperty(Controller, TEXT("PanAction"), PanAct);
            SetControllerObjectProperty(Controller, TEXT("TogglePauseAction"), PauseAct);
            SetControllerObjectProperty(Controller, TEXT("Speed1Action"), Speed1Act);
            SetControllerObjectProperty(Controller, TEXT("Speed2Action"), Speed2Act);
            SetControllerObjectProperty(Controller, TEXT("Speed3Action"), Speed3Act);
            SetControllerObjectProperty(Controller, TEXT("KeyReferenceAction"), KeyRefAct);
            SetControllerObjectProperty(Controller, TEXT("MenuAction"), MenuAct);

            if (UEnhancedInputComponent* EnhancedInput = Cast<UEnhancedInputComponent>(Controller->InputComponent))
            {
                EnhancedInput->ClearActionBindings();
            }
            Controller->SetupInputComponent();
        }

        Controller->SetInputMappingEnabled(true);
        RebuildMappingsImmediate();
    }

    void RebuildMappingsImmediate()
    {
        if (!LocalPlayer)
        {
            return;
        }
        if (UEnhancedInputLocalPlayerSubsystem* InputSub =
                LocalPlayer->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>())
        {
            FModifyContextOptions ForceOpts;
            ForceOpts.bForceImmediately = true;
            InputSub->RequestRebuildControlMappings(ForceOpts);
        }
    }

    void TickFrame()
    {
        if (WorldSub)
        {
            WorldSub->Tick(1.0f / 60.0f);
        }
        if (Controller)
        {
            Controller->PlayerTick(1.0f / 60.0f);
        }
        if (Pawn)
        {
            Pawn->Tick(1.0f / 60.0f);
        }
    }

    void SendKeyEvent(const FKey& Key, EInputEvent Event, float Amount)
    {
        if (!Controller)
        {
            return;
        }
        Controller->InputKey(FInputKeyEventArgs(nullptr, INPUTDEVICEID_NONE, Key, Event, Amount, false, 0u));
    }

    void SendKeyAndTick(const FKey& Key)
    {
        SendKeyEvent(Key, IE_Pressed, 1.0f);
        TickFrame();
        SendKeyEvent(Key, IE_Released, 0.0f);
        TickFrame();
    }

    bool Setup(const TCHAR* WorldName)
    {
        if (!GEngine)
        {
            return false;
        }
        World = UWorld::CreateWorld(EWorldType::Game, false, WorldName);
        if (!World)
        {
            return false;
        }
        FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
        Context.SetCurrentWorld(World);

        GameInstance = TStrongObjectPtr<UGameInstance>(NewObject<UGameInstance>(GEngine));
        Context.OwningGameInstance = GameInstance.Get();
        World->SetGameInstance(GameInstance.Get());
        GameInstance->Init();

        LocalPlayer = NewObject<ULocalPlayer>(GEngine);
        if (!LocalPlayer)
        {
            return false;
        }
        GameInstance->AddLocalPlayer(LocalPlayer, FPlatformUserId::CreateFromInternalId(0));

        const FURL EmptyUrl;
        World->InitializeActorsForPlay(EmptyUrl);
        if (AWorldSettings* Settings = World->GetWorldSettings())
        {
            Settings->NotifyBeginPlay();
            Settings->NotifyMatchStarted();
        }
        World->BeginPlay();

        FActorSpawnParameters SpawnParams;
        SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        Pawn = World->SpawnActor<AMurimCameraPawn>(AMurimCameraPawn::StaticClass(), FVector(-22000.0, 0.0, 0.0),
                                                   FRotator::ZeroRotator, SpawnParams);
        Controller = World->SpawnActor<AMurimPlayerController>(AMurimPlayerController::StaticClass(),
                                                               FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
        if (!Pawn || !Controller)
        {
            return false;
        }
        Controller->SetPlayer(LocalPlayer);
        Controller->Possess(Pawn);
        EnsureEnhancedInputMappings();

        WorldSub = World->GetSubsystem<UMurimWorldSubsystem>();
        ShellSub = GameInstance->GetSubsystem<UMurimShellSubsystem>();
        return WorldSub != nullptr && ShellSub != nullptr && Controller->PlayerInput != nullptr &&
               Controller->InputComponent != nullptr;
    }
};
} // namespace

// T-ENG-10: Pointer blocking over panels, drag continuation, key-ref W pan, Menu hold gating, no focus, and world
// clicks.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameShellInputGatingTest, "Murim.Game.Shell.T_ENG_10_InputGatingAndPanels",
                                 ShellTestFlags)

bool FMurimGameShellInputGatingTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    FMurimShellTestRig Rig;
    TestTrue(TEXT("T-ENG-10 initialized isolated shell rig"), Rig.Setup(TEXT("MurimShellTest10")));
    if (!Rig.World || !Rig.Controller || !Rig.Pawn || !Rig.WorldSub || !Rig.ShellSub)
    {
        return false;
    }

    Rig.ShellSub->BindRevealedWorldForTest(Rig.World);
    Rig.RebuildMappingsImmediate();
    UMurimClockPanel* ClockPanel = Rig.ShellSub->GetClockPanelWidget();
    TestNotNull(TEXT("T-ENG-10 ClockPanel present"), ClockPanel);
    if (!ClockPanel)
    {
        return false;
    }
    TSharedPtr<SWidget> ClockSlate = ClockPanel->TakeWidget();
    ClockPanel->NativeConstruct();

    const FGeometry DummyGeom;
    const FPointerEvent DummyMouse;

    // 1. Pointer over ClockPanel: blocks edge pan, wheel, and MMB.
    ClockPanel->NativeOnMouseEnter(DummyGeom, DummyMouse);
    TestTrue(TEXT("T-ENG-10 ClockPanel reports pointer over panel"), ClockPanel->IsPointerOverPanel());
    TestTrue(TEXT("T-ENG-10 Controller reports pointer over panel"), Rig.Controller->IsAnyPointerOverPanel());

    const FReply WheelReply = ClockPanel->NativeOnMouseWheel(DummyGeom, DummyMouse);
    TestTrue(TEXT("T-ENG-10 ClockPanel consumes mouse wheel"), WheelReply.IsEventHandled());

    const FPointerEvent MmbEvent(0, FVector2D::ZeroVector, FVector2D::ZeroVector, TSet<FKey>{EKeys::MiddleMouseButton},
                                 EKeys::MiddleMouseButton, 0.0f, FModifierKeysState());
    const FReply MmbReply = ClockPanel->NativeOnMouseButtonDown(DummyGeom, MmbEvent);
    TestTrue(TEXT("T-ENG-10 ClockPanel consumes MMB down"), MmbReply.IsEventHandled());

    // Simulate top-edge pan input while pointer is over ClockPanel -> suppressed by controller.
    const FVector2D FocusBefore = Rig.Pawn->GetRig().GetFocus();
    FMurimCameraRigInput EdgeAttempt;
    EdgeAttempt.EdgeDir = FVector2D(1.0, 0.0);
    EdgeAttempt.bPointerOverPanel = Rig.Controller->IsAnyPointerOverPanel();
    Rig.Pawn->SetContinuousInput(EdgeAttempt);
    Rig.Pawn->Tick(1.0f / 60.0f);
    TestEqual(TEXT("T-ENG-10 no edge pan while pointer over ClockPanel"), Rig.Pawn->GetRig().GetFocus(), FocusBefore);

    // 2. Drag begun on land continues when pointer crosses panel at screen edge, and edge pan stays off.
    ClockPanel->NativeOnMouseLeave(DummyMouse);
    TestFalse(TEXT("T-ENG-10 pointer left ClockPanel"), Rig.Controller->IsAnyPointerOverPanel());
    Rig.Controller->SetOrbitHeldForTest(true);
    ClockPanel->NativeOnMouseEnter(DummyGeom, DummyMouse);

    const double YawBefore = Rig.Pawn->GetRig().GetYawDeg();
    Rig.Controller->InjectOrbitRawMouseDelta(FVector2D(40.0, 0.0));
    Rig.Controller->PlayerTick(1.0f / 60.0f);
    Rig.Pawn->Tick(1.0f / 60.0f);
    TestTrue(TEXT("T-ENG-10 orbit drag continues over panel"), Rig.Pawn->GetRig().GetYawDeg() > YawBefore + 5.0);
    TestEqual(TEXT("T-ENG-10 no edge pan during drag over panel"), Rig.Pawn->GetRig().GetPanVelocity(),
              FVector2D::ZeroVector);

    Rig.Controller->SetOrbitHeldForTest(false);
    ClockPanel->NativeOnMouseLeave(DummyMouse);

    // 3. Key-reference panel: blocks wheel & MMB while W still pans.
    Rig.ShellSub->HandleKeyReferenceRequested();
    UMurimKeyReference* KeyRef = Rig.ShellSub->GetKeyReferenceWidget();
    TestNotNull(TEXT("T-ENG-10 KeyReference created"), KeyRef);
    if (!KeyRef)
    {
        return false;
    }
    TSharedPtr<SWidget> KeyRefSlate = KeyRef->TakeWidget();
    KeyRef->NativeConstruct();
    KeyRef->NativeOnMouseEnter(DummyGeom, DummyMouse);
    TestTrue(TEXT("T-ENG-10 KeyReference reports pointer over panel"), Rig.Controller->IsAnyPointerOverPanel());
    TestTrue(TEXT("T-ENG-10 KeyReference consumes wheel"),
             KeyRef->NativeOnMouseWheel(DummyGeom, DummyMouse).IsEventHandled());
    TestTrue(TEXT("T-ENG-10 KeyReference consumes MMB"),
             KeyRef->NativeOnMouseButtonDown(DummyGeom, MmbEvent).IsEventHandled());

    Rig.SendKeyEvent(EKeys::W, IE_Pressed, 1.0f);
    Rig.TickFrame();
    TestTrue(TEXT("T-ENG-10 W still pans while pointer over KeyReference"),
             Rig.Pawn->GetRig().GetPanVelocity().Size() > 0.0);
    Rig.SendKeyEvent(EKeys::W, IE_Released, 0.0f);
    Rig.TickFrame();
    KeyRef->NativeOnMouseLeave(DummyMouse);
    Rig.Pawn->GetRig().CancelMotionForFocusLoss();

    // Esc closes KeyReference, then Esc opens EscMenu.
    Rig.SendKeyAndTick(EKeys::Escape);
    TestFalse(TEXT("T-ENG-10 Esc closes KeyReference first"), Rig.ShellSub->IsKeyReferenceVisible());
    TestFalse(TEXT("T-ENG-10 EscMenu not open yet"), Rig.ShellSub->IsEscMenuVisible());

    // Positive baseline via Controller->InputKey while menu is closed: W pans, Space pauses/resumes, 1-3 select
    // speeds, F1 toggles KeyReference.
    Rig.SendKeyEvent(EKeys::W, IE_Pressed, 1.0f);
    Rig.TickFrame();
    TestTrue(TEXT("T-ENG-10 baseline W pans via EnhancedInput"), Rig.Pawn->GetRig().GetPanVelocity().Size() > 0.0);
    Rig.SendKeyEvent(EKeys::W, IE_Released, 0.0f);
    Rig.TickFrame();
    Rig.Pawn->GetRig().CancelMotionForFocusLoss();

    Rig.SendKeyAndTick(EKeys::SpaceBar);
    TestFalse(TEXT("T-ENG-10 baseline Space toggles pause"), Rig.WorldSub->IsRunning());
    Rig.SendKeyAndTick(EKeys::SpaceBar);
    TestTrue(TEXT("T-ENG-10 baseline Space resumes"), Rig.WorldSub->IsRunning());

    Rig.SendKeyAndTick(EKeys::Two);
    TestEqual(TEXT("T-ENG-10 baseline key 2 selects Fast"), static_cast<uint8>(Rig.WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Fast));
    Rig.SendKeyAndTick(EKeys::Three);
    TestEqual(TEXT("T-ENG-10 baseline key 3 selects Fastest"), static_cast<uint8>(Rig.WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Fastest));
    Rig.SendKeyAndTick(EKeys::One);
    TestEqual(TEXT("T-ENG-10 baseline key 1 selects Ordinary"), static_cast<uint8>(Rig.WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Ordinary));

    Rig.SendKeyAndTick(EKeys::F1);
    TestTrue(TEXT("T-ENG-10 baseline F1 opens KeyReference"), Rig.ShellSub->IsKeyReferenceVisible());
    Rig.SendKeyAndTick(EKeys::F1);
    TestFalse(TEXT("T-ENG-10 baseline F1 closes KeyReference"), Rig.ShellSub->IsKeyReferenceVisible());

    // 4. EscMenu open: blocks W, Space, F1, 1-3, wheel, and ClockPanel clicks; Esc resumes.
    Rig.SendKeyAndTick(EKeys::Escape);
    TestTrue(TEXT("T-ENG-10 EscMenu open via Escape key"), Rig.ShellSub->IsEscMenuVisible());
    TestTrue(TEXT("T-ENG-10 Menu hold set"), EnumHasAnyFlags(Rig.WorldSub->GetHolds(), Murim::EHold::Menu));

    UMurimEscMenu* EscMenu = Rig.ShellSub->GetEscMenuWidget();
    TestNotNull(TEXT("T-ENG-10 EscMenu widget valid"), EscMenu);
    if (EscMenu)
    {
        TestTrue(TEXT("T-ENG-10 EscMenu consumes mouse wheel"),
                 EscMenu->NativeOnMouseWheel(DummyGeom, DummyMouse).IsEventHandled());
        TestTrue(TEXT("T-ENG-10 EscMenu consumes MMB down"),
                 EscMenu->NativeOnMouseButtonDown(DummyGeom, MmbEvent).IsEventHandled());
    }

    const int64 TickAtMenu = Rig.WorldSub->GetTick();
    const FVector2D FocusAtMenu = Rig.Pawn->GetRig().GetFocus();
    const double YawAtMenu = Rig.Pawn->GetRig().GetYawDeg();

    Rig.SendKeyEvent(EKeys::W, IE_Pressed, 1.0f);
    Rig.TickFrame();
    Rig.SendKeyEvent(EKeys::W, IE_Released, 0.0f);
    Rig.TickFrame();

    Rig.SendKeyAndTick(EKeys::SpaceBar);
    Rig.SendKeyAndTick(EKeys::Two);
    Rig.SendKeyAndTick(EKeys::Three);
    Rig.SendKeyAndTick(EKeys::One);
    Rig.SendKeyAndTick(EKeys::F1);

    Rig.Controller->SetOrbitHeldForTest(true);
    Rig.Controller->InjectOrbitRawMouseDelta(FVector2D(50.0, 0.0));
    Rig.TickFrame();
    Rig.Controller->SetOrbitHeldForTest(false);

    TestEqual(TEXT("T-ENG-10 W pan ignored while Menu open"), Rig.Pawn->GetRig().GetPanVelocity(),
              FVector2D::ZeroVector);
    TestEqual(TEXT("T-ENG-10 focus unchanged while Menu open"), Rig.Pawn->GetRig().GetFocus(), FocusAtMenu);
    TestEqual(TEXT("T-ENG-10 orbit ignored while Menu open"), Rig.Pawn->GetRig().GetYawDeg(), YawAtMenu);
    TestFalse(TEXT("T-ENG-10 F1 ignored while Menu open"), Rig.ShellSub->IsKeyReferenceVisible());
    TestFalse(TEXT("T-ENG-10 Space toggle ignored while Menu open"), Rig.WorldSub->IsRunning());
    TestEqual(TEXT("T-ENG-10 1-3 speeds ignored while Menu open"), static_cast<uint8>(Rig.WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Ordinary));

    ClockPanel->HandleFastestClicked();
    ClockPanel->HandlePauseClicked();
    TestEqual(TEXT("T-ENG-10 ClockPanel clicks ignored while Menu open"), static_cast<uint8>(Rig.WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Ordinary));
    TestTrue(TEXT("T-ENG-10 Menu hold remains set"), EnumHasAnyFlags(Rig.WorldSub->GetHolds(), Murim::EHold::Menu));
    TestEqual(TEXT("T-ENG-10 tick unchanged while Menu open"), Rig.WorldSub->GetTick(), TickAtMenu);

    Rig.SendKeyAndTick(EKeys::Escape);
    TestFalse(TEXT("T-ENG-10 Esc resumes from Menu"), Rig.ShellSub->IsEscMenuVisible());
    TestFalse(TEXT("T-ENG-10 Menu hold cleared"), EnumHasAnyFlags(Rig.WorldSub->GetHolds(), Murim::EHold::Menu));
    TestTrue(TEXT("T-ENG-10 sim running after Esc resume"), Rig.WorldSub->IsRunning());

    // 5. Tab and arrow keys give no widget focus, and after speed click Space only toggles pause.
    if (FSlateApplication::IsInitialized())
    {
        const TSharedRef<FNavigationConfig> NavConfig = FSlateApplication::Get().GetNavigationConfig();
        TestFalse(TEXT("T-ENG-10 bTabNavigation disabled"), NavConfig->bTabNavigation);
        TestFalse(TEXT("T-ENG-10 bKeyNavigation disabled"), NavConfig->bKeyNavigation);
        TestFalse(TEXT("T-ENG-10 bAnalogNavigation disabled"), NavConfig->bAnalogNavigation);
    }
    TestFalse(TEXT("T-ENG-10 ClockPanel not focusable"), ClockPanel->NativeSupportsKeyboardFocus());
    TestFalse(TEXT("T-ENG-10 KeyReference not focusable"), KeyRef->NativeSupportsKeyboardFocus());

    ClockPanel->HandleFastClicked();
    TestEqual(TEXT("T-ENG-10 Fast speed selected by click"), static_cast<uint8>(Rig.WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Fast));
    Rig.SendKeyAndTick(EKeys::SpaceBar);
    TestFalse(TEXT("T-ENG-10 Space toggles pause after button click"), Rig.WorldSub->IsRunning());
    TestEqual(TEXT("T-ENG-10 speed stays Fast on pause"), static_cast<uint8>(Rig.WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Fast));
    Rig.SendKeyAndTick(EKeys::SpaceBar);
    TestTrue(TEXT("T-ENG-10 Space resumes at Fast"), Rig.WorldSub->IsRunning());

    // 6. Left/right clicks on the land change nothing (no click events, no holds, no panels opened).
    TestFalse(TEXT("T-ENG-10 world click events disabled"), Rig.Controller->bEnableClickEvents);
    TestFalse(TEXT("T-ENG-10 world mouse-over events disabled"), Rig.Controller->bEnableMouseOverEvents);
    TestEqual(TEXT("T-ENG-10 no holds from world state"), static_cast<uint8>(Rig.WorldSub->GetHolds()),
              static_cast<uint8>(Murim::EHold::None));

    return true;
}

// T-ENG-12: Boot loading, 30-frame reveal, fullscreen/pointer lock, deactivation/reactivation, Quit, and no save files.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameShellLaunchMenuFocusTest, "Murim.Game.Shell.T_ENG_12_LaunchMenuAndFocus",
                                 ShellTestFlags)

bool FMurimGameShellLaunchMenuFocusTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    FMurimShellTestRig Rig;
    TestTrue(TEXT("T-ENG-12 initialized isolated shell rig"), Rig.Setup(TEXT("MurimShellTest12")));
    if (!Rig.World || !Rig.Controller || !Rig.Pawn || !Rig.WorldSub || !Rig.ShellSub)
    {
        return false;
    }

    int32 ExitCallbackCount = 0;
    Rig.ShellSub->SetExitCallbackForTest([&ExitCallbackCount]() { ++ExitCallbackCount; });
    Rig.ShellSub->SetTestHomeValleyReadyOverride(true, false);

    // 1. Start Boot sequence: loading widget present, Loading hold set, input mapping disabled.
    Rig.ShellSub->StartBootSequence(Rig.World);
    TestTrue(TEXT("T-ENG-12 Loading screen visible on Boot"), Rig.ShellSub->IsLoadingScreenVisible());
    TestFalse(TEXT("T-ENG-12 ClockPanel hidden during Boot"), Rig.ShellSub->IsClockPanelVisible());
    TestTrue(TEXT("T-ENG-12 Loading hold active"), EnumHasAnyFlags(Rig.WorldSub->GetHolds(), Murim::EHold::Loading));
    TestFalse(TEXT("T-ENG-12 InputMapping disabled during Boot"), Rig.Controller->IsInputMappingEnabled());

    // Inputs during loading have no effect.
    Rig.ShellSub->HandleKeyReferenceRequested();
    Rig.ShellSub->HandleMenuRequested();
    TestFalse(TEXT("T-ENG-12 F1 ignored during loading"), Rig.ShellSub->IsKeyReferenceVisible());
    TestFalse(TEXT("T-ENG-12 Esc ignored during loading"), Rig.ShellSub->IsEscMenuVisible());

    // Loading mark rotates at 180 deg/s in NativeTick.
    if (UMurimLoadingScreen* Loading = Rig.ShellSub->GetLoadingWidget())
    {
        Loading->NativeTick(FGeometry(), 0.5f);
        TestTrue(TEXT("T-ENG-12 loading mark rotates 90 deg in 0.5s"),
                 FMath::IsNearlyEqual(Loading->GetRotationAngleDeg(), 90.0f, 0.1f));
    }

    // 2. Ready condition requires level ready + 30 rendered frames.
    for (int32 i = 0; i < 10; ++i)
    {
        Rig.ShellSub->TickLoading(1.0f / 60.0f);
    }
    TestFalse(TEXT("T-ENG-12 not revealed while HomeValley not ready"), Rig.ShellSub->IsValleyRevealed());

    Rig.ShellSub->SetTestHomeValleyReadyOverride(true, true);
    for (int32 i = 0; i < UMurimShellSubsystem::RequiredReadyFrames - 1; ++i)
    {
        Rig.ShellSub->TickLoading(1.0f / 60.0f);
    }
    TestFalse(TEXT("T-ENG-12 not revealed before 30 ready frames"), Rig.ShellSub->IsValleyRevealed());
    TestTrue(TEXT("T-ENG-12 loading screen still visible at 29 frames"), Rig.ShellSub->IsLoadingScreenVisible());

    Rig.ShellSub->TickLoading(1.0f / 60.0f); // 30th frame
    TestTrue(TEXT("T-ENG-12 revealed on 30th ready frame"), Rig.ShellSub->IsValleyRevealed());
    TestFalse(TEXT("T-ENG-12 loading screen removed on reveal"), Rig.ShellSub->IsLoadingScreenVisible());
    TestTrue(TEXT("T-ENG-12 ClockPanel visible on reveal"), Rig.ShellSub->IsClockPanelVisible());
    TestTrue(TEXT("T-ENG-12 InputMapping enabled on reveal"), Rig.Controller->IsInputMappingEnabled());
    TestTrue(TEXT("T-ENG-12 system cursor visible on reveal"), Rig.Controller->bShowMouseCursor);
    TestEqual(TEXT("T-ENG-12 window mode borderless fullscreen"),
              static_cast<uint8>(Rig.ShellSub->GetAppliedWindowMode()),
              static_cast<uint8>(EWindowMode::WindowedFullscreen));

    // Check initial simulation & rig state on reveal.
    const Murim::FCalendarDate Date = Rig.WorldSub->GetDate();
    TestEqual(TEXT("T-ENG-12 reveal Year == 1"), Date.Year, static_cast<int64>(1));
    TestEqual(TEXT("T-ENG-12 reveal Season == Spring"), static_cast<uint8>(Date.Season),
              static_cast<uint8>(Murim::ESeason::Spring));
    TestEqual(TEXT("T-ENG-12 reveal Day == 1"), Date.Day, 1);
    TestEqual(TEXT("T-ENG-12 reveal TickOfDay == 2400"), Date.TickOfDay, 2400);
    TestEqual(TEXT("T-ENG-12 reveal Weather == Clear"), static_cast<uint8>(Rig.WorldSub->GetWeather().Current),
              static_cast<uint8>(Murim::EWeather::Clear));
    TestTrue(TEXT("T-ENG-12 reveal running"), Rig.WorldSub->IsRunning());
    TestEqual(TEXT("T-ENG-12 reveal Ordinary speed"), static_cast<uint8>(Rig.WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Ordinary));

    const FMurimCameraConfig CamDefaults;
    TestTrue(TEXT("T-ENG-12 reveal rig Focus at Home"),
             Rig.Pawn->GetRig().GetFocus().Equals(CamDefaults.HomeFocusCm, 1e-4));
    TestTrue(TEXT("T-ENG-12 reveal rig Yaw == 0"), FMath::IsNearlyEqual(Rig.Pawn->GetRig().GetYawDeg(), 0.0, 1e-4));
    TestTrue(TEXT("T-ENG-12 reveal rig Arm == ArmHomeCm"),
             FMath::IsNearlyEqual(Rig.Pawn->GetRig().GetArmCm(), CamDefaults.ArmHomeCm, 1e-4));
    TestTrue(TEXT("T-ENG-12 reveal rig TiltOffset == 0"),
             FMath::IsNearlyEqual(Rig.Pawn->GetRig().GetTiltOffsetDeg(), 0.0, 1e-4));

    // 3. Deactivate while W held and zooming at Fast -> tick frozen; reactivate -> Fast running, velocities zero.
    Rig.WorldSub->SelectSpeed(Murim::EClockSpeed::Fast);
    FMurimCameraRigInput ActiveMotion;
    ActiveMotion.KeyDir = FVector2D(1.0, 0.0);
    ActiveMotion.WheelNotches = 3.0;
    Rig.Pawn->GetRig().Step(1.0 / 60.0, ActiveMotion);
    TestTrue(TEXT("T-ENG-12 rig moving before deactivate"), Rig.Pawn->GetRig().GetPanVelocity().Size() > 10.0);
    TestNotEqual(TEXT("T-ENG-12 ArmTarget differs from Arm while zooming"), Rig.Pawn->GetRig().GetArmTargetCm(),
                 Rig.Pawn->GetRig().GetArmCm());

    Rig.ShellSub->HandleApplicationWillDeactivate();
    TestFalse(TEXT("T-ENG-12 paused on deactivate"), Rig.WorldSub->IsRunning());
    TestTrue(TEXT("T-ENG-12 Unfocused hold set"), EnumHasAnyFlags(Rig.WorldSub->GetHolds(), Murim::EHold::Unfocused));

    const int64 TickDuringFocusLoss = Rig.WorldSub->GetTick();
    for (int32 i = 0; i < 30; ++i)
    {
        Rig.WorldSub->Tick(1.0f / 60.0f);
    }
    TestEqual(TEXT("T-ENG-12 tick frozen while deactivated"), Rig.WorldSub->GetTick(), TickDuringFocusLoss);

    Rig.ShellSub->HandleApplicationHasReactivated();
    TestTrue(TEXT("T-ENG-12 running again after reactivate"), Rig.WorldSub->IsRunning());
    TestEqual(TEXT("T-ENG-12 speed Fast preserved"), static_cast<uint8>(Rig.WorldSub->GetSpeed()),
              static_cast<uint8>(Murim::EClockSpeed::Fast));
    TestEqual(TEXT("T-ENG-12 PanVelocity zeroed on focus loss"), Rig.Pawn->GetRig().GetPanVelocity(),
              FVector2D::ZeroVector);
    TestEqual(TEXT("T-ENG-12 YawVelocity zeroed on focus loss"), Rig.Pawn->GetRig().GetYawVelocity(), 0.0);
    TestTrue(TEXT("T-ENG-12 ArmTargetCm == ArmCm on focus loss"),
             FMath::IsNearlyEqual(Rig.Pawn->GetRig().GetArmTargetCm(), Rig.Pawn->GetRig().GetArmCm(), 1e-6));

    // 4. Deactivate while paused, with menu open, and with key-reference panel open -> states unchanged on return.
    Rig.WorldSub->TogglePause();
    Rig.ShellSub->HandleApplicationWillDeactivate();
    Rig.ShellSub->HandleApplicationHasReactivated();
    TestFalse(TEXT("T-ENG-12 user pause preserved across deactivate"), Rig.WorldSub->IsRunning());
    TestTrue(TEXT("T-ENG-12 IsUserPaused still true"), Rig.WorldSub->IsUserPaused());
    Rig.WorldSub->TogglePause();

    Rig.ShellSub->HandleKeyReferenceRequested();
    TestTrue(TEXT("T-ENG-12 KeyReference open before deactivate"), Rig.ShellSub->IsKeyReferenceVisible());
    Rig.ShellSub->HandleApplicationWillDeactivate();
    Rig.ShellSub->HandleApplicationHasReactivated();
    TestTrue(TEXT("T-ENG-12 KeyReference still open on return"), Rig.ShellSub->IsKeyReferenceVisible());
    Rig.ShellSub->HandleMenuRequested(); // closes KeyReference

    Rig.ShellSub->HandleMenuRequested(); // opens EscMenu
    TestTrue(TEXT("T-ENG-12 EscMenu open before deactivate"), Rig.ShellSub->IsEscMenuVisible());
    Rig.ShellSub->HandleApplicationWillDeactivate();
    Rig.ShellSub->HandleApplicationHasReactivated();
    TestTrue(TEXT("T-ENG-12 EscMenu still open on return"), Rig.ShellSub->IsEscMenuVisible());
    TestTrue(TEXT("T-ENG-12 Menu hold still active on return"),
             EnumHasAnyFlags(Rig.WorldSub->GetHolds(), Murim::EHold::Menu));

    // 5. Quit button and window-close path both request exit without a prompt.
    if (UMurimEscMenu* EscMenu = Rig.ShellSub->GetEscMenuWidget())
    {
        EscMenu->HandleQuitClicked();
    }
    TestEqual(TEXT("T-ENG-12 Quit triggers immediate exit"), ExitCallbackCount, 1);
    TestTrue(TEXT("T-ENG-12 WasExitRequested true"), Rig.ShellSub->WasExitRequested());

    TestTrue(TEXT("T-ENG-12 HandleSystemWindowClose allows close"), Rig.ShellSub->HandleSystemWindowClose());
    TestEqual(TEXT("T-ENG-12 window close takes same exit path"), ExitCallbackCount, 2);

    // 6. No save file created.
    TArray<FString> SaveFiles;
    const FString SaveDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"));
    IFileManager::Get().FindFilesRecursive(SaveFiles, *SaveDir, TEXT("*.sav"), true, false);
    TestEqual(TEXT("T-ENG-12 no save files created"), SaveFiles.Num(), 0);

    return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
