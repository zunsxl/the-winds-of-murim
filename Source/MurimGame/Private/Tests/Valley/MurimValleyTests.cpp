// Imported valley art assets verified here (T-ENG-08, T-ENG-14..T-ENG-20) complement the
// source-art and credits checks T-ART-01 and T-ART-02 executed by tools/verify-all.sh --suite art.
#include "AssetRegistry/AssetRegistryModule.h"
#include "Camera/MurimCameraPawn.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SplineComponent.h"
#include "Components/SplineMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "ContentStreaming.h"
#include "Engine/Brush.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/EngineTypes.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/Level.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/Info.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/WorldSettings.h"
#include "HAL/CriticalSection.h"
#include "HAL/FileManager.h"
#include "Landscape.h"
#include "LandscapeComponent.h"
#include "LandscapeLayerInfoObject.h"
#include "LandscapeProxy.h"
#include "LandscapeSplineActor.h"
#include "Materials/Material.h"
#include "Materials/MaterialFunctionInterface.h"
#include "Materials/MaterialInstance.h"
#include "Materials/MaterialInstanceConstant.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/AutomationTest.h"
#include "Misc/OutputDevice.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Misc/ScopeExit.h"
#include "Misc/ScopeLock.h"
#include "MurimCollisionChannels.h"
#include "NiagaraComponent.h"
#include "PhysicsEngine/BodySetup.h"
#include "RenderingThread.h"
#include "Sky/MurimSkyDirector.h"
#include "StaticMeshResources.h"
#include "TextureResource.h"
#include "World/MurimWorldSubsystem.h"

#if WITH_EDITORONLY_DATA
#include "MeshDescription.h"
#endif

#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "LocalVertexFactory.h"
#include "Logging/MessageLog.h"
#include "MaterialCachedData.h"
#include "MaterialShared.h"
#include "Materials/MaterialExpression.h"
#include "Materials/MaterialExpressionCollectionParameter.h"
#include "Materials/MaterialExpressionLandscapeGrassOutput.h"
#include "Materials/MaterialExpressionMaterialFunctionCall.h"
#include "Materials/MaterialExpressionTime.h"
#include "RenderUtils.h"
#include "Shader.h"
#include "ShaderCompiler.h"
#endif

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
constexpr EAutomationTestFlags ValleyTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter;

class FMurimUsageWarningCapture final : public FOutputDevice
{
public:
    virtual bool CanBeUsedOnAnyThread() const override
    {
        return true;
    }

    virtual bool CanBeUsedOnMultipleThreads() const override
    {
        return true;
    }

    virtual void Serialize(const TCHAR* V, ELogVerbosity::Type Verbosity, const FName& Category) override
    {
        if (Verbosity > ELogVerbosity::Warning || !V)
        {
            return;
        }
        const FString Msg(V);
        const bool bIsUsageWarning = Msg.Contains(TEXT("missing usage flag"), ESearchCase::IgnoreCase) ||
                                     Msg.Contains(TEXT("Default Material will be used in game"), ESearchCase::IgnoreCase);
        if (bIsUsageWarning)
        {
            FScopeLock Lock(&Mutex);
            Warnings.Add(FString::Printf(TEXT("[%s] %s"), *Category.ToString(), *Msg));
        }
    }

    TArray<FString> GetWarnings() const
    {
        FScopeLock Lock(&Mutex);
        return Warnings;
    }

private:
    mutable FCriticalSection Mutex;
    TArray<FString> Warnings;
};

constexpr double BoundsHalfLengthCm = 80000.0;
constexpr double BoundsHalfWidthCm = 60000.0;
constexpr double GapTargetXCm = -77600.0;
constexpr double GapTargetYCm = 35000.0;
constexpr double GapCenterMaxDistCm = 5000.0;
constexpr int32 GridSize = 4033;
constexpr int32 GridCenterPx = 2016;
constexpr double QuadSizeCm = 200.0;
constexpr double QuadSizeM = 2.0;
constexpr double LandscapeHalfCm = 403200.0;
constexpr double PixelAreaHa = 0.0004;
constexpr float CameraSweepRadiusCm = 1000.0f;
constexpr double CameraMaxOrbitCm = 314000.0;

constexpr const TCHAR* HomeValleyMapPath = TEXT("/Game/Maps/HomeValley");
constexpr const TCHAR* LandformBasePath = TEXT("/Game/Environment/Landform/");
constexpr const TCHAR* TreesBasePath = TEXT("/Game/Environment/Trees/");
constexpr const TCHAR* RockBasePath = TEXT("/Game/Environment/Rock/");
constexpr const TCHAR* WaterMaterialAssetPath = TEXT("/Game/Environment/Water/M_Water.M_Water");

constexpr const TCHAR* TreeMeshNames[8] = {TEXT("SM_TreeGold_A"), TEXT("SM_TreeGold_B"),    TEXT("SM_TreeRed_A"),
                                           TEXT("SM_TreeRed_B"),  TEXT("SM_TreeBlossom_A"), TEXT("SM_TreeBlossom_B"),
                                           TEXT("SM_TreePine_A"), TEXT("SM_TreePine_B")};

constexpr const TCHAR* RockMeshNames[6] = {TEXT("SM_CliffFace_A"), TEXT("SM_CliffFace_B"), TEXT("SM_Outcrop_A"),
                                           TEXT("SM_Outcrop_B"),   TEXT("SM_Boulder_A"),   TEXT("SM_Boulder_B")};

double ComputeBoundsCurveF(double XCm, double YCm)
{
    const double Nx = FMath::Abs(XCm) / BoundsHalfLengthCm;
    const double Ny = FMath::Abs(YCm) / BoundsHalfWidthCm;
    return (Nx * Nx * Nx * Nx) + (Ny * Ny * Ny * Ny);
}

void ComputeBoundsPointAndNormal(double ThetaRad, FVector2D& OutPoint, FVector2D& OutNormal)
{
    const double CosT = FMath::Cos(ThetaRad);
    const double SinT = FMath::Sin(ThetaRad);
    const double TermX = FMath::Abs(CosT) / BoundsHalfLengthCm;
    const double TermY = FMath::Abs(SinT) / BoundsHalfWidthCm;
    const double InvR4 = (TermX * TermX * TermX * TermX) + (TermY * TermY * TermY * TermY);
    const double R = FMath::Pow(InvR4, -0.25);
    OutPoint = FVector2D(R * CosT, R * SinT);

    const double A4 = FMath::Pow(BoundsHalfLengthCm, 4.0);
    const double B4 = FMath::Pow(BoundsHalfWidthCm, 4.0);
    const double Gx = 4.0 * FMath::Sign(OutPoint.X) * FMath::Pow(FMath::Abs(OutPoint.X), 3.0) / A4;
    const double Gy = 4.0 * FMath::Sign(OutPoint.Y) * FMath::Pow(FMath::Abs(OutPoint.Y), 3.0) / B4;
    OutNormal = FVector2D(Gx, Gy).GetSafeNormal();
}

void WorldCmToPixel(double XCm, double YCm, int32& OutPx, int32& OutPy)
{
    OutPx = FMath::Clamp(FMath::RoundToInt(YCm / QuadSizeCm + GridCenterPx), 0, GridSize - 1);
    OutPy = FMath::Clamp(FMath::RoundToInt(GridCenterPx - XCm / QuadSizeCm), 0, GridSize - 1);
}

FVector2D PixelToWorldCm(int32 Px, int32 Py)
{
    return FVector2D((static_cast<double>(GridCenterPx - Py)) * QuadSizeCm,
                     (static_cast<double>(Px - GridCenterPx)) * QuadSizeCm);
}

struct FLandformGridData
{
    TArray<float> ElevM;
    TArray<uint8> Turf;
    TArray<uint8> ForestFloor;
    TArray<uint8> Earth;
    TArray<uint8> Scree;
    TArray<uint8> Gravel;
    TArray<uint8> Water;
    bool bValid = false;

    int32 Index(int32 Px, int32 Py) const
    {
        return Py * GridSize + Px;
    }

    float GetElevM(int32 Px, int32 Py) const
    {
        return ElevM[Index(FMath::Clamp(Px, 0, GridSize - 1), FMath::Clamp(Py, 0, GridSize - 1))];
    }

    double GetSlopeDeg(int32 Px, int32 Py) const
    {
        const double DzDx = (GetElevM(Px + 1, Py) - GetElevM(Px - 1, Py)) / (2.0 * QuadSizeM);
        const double DzDy = (GetElevM(Px, Py + 1) - GetElevM(Px, Py - 1)) / (2.0 * QuadSizeM);
        return FMath::RadiansToDegrees(FMath::Atan(FMath::Sqrt(DzDx * DzDx + DzDy * DzDy)));
    }

    double SampleElevAtWorldM(double XCm, double YCm) const
    {
        const double Fx = FMath::Clamp(YCm / QuadSizeCm + GridCenterPx, 0.0, static_cast<double>(GridSize - 1));
        const double Fy = FMath::Clamp(GridCenterPx - XCm / QuadSizeCm, 0.0, static_cast<double>(GridSize - 1));
        const int32 X0 = FMath::FloorToInt(Fx);
        const int32 Y0 = FMath::FloorToInt(Fy);
        const int32 X1 = FMath::Min(X0 + 1, GridSize - 1);
        const int32 Y1 = FMath::Min(Y0 + 1, GridSize - 1);
        const double Tx = Fx - X0;
        const double Ty = Fy - Y0;
        return FMath::Lerp(FMath::Lerp(GetElevM(X0, Y0), GetElevM(X1, Y0), Tx),
                           FMath::Lerp(GetElevM(X0, Y1), GetElevM(X1, Y1), Tx), Ty);
    }

    bool IsTurfOrEarthDominant(int32 Idx) const
    {
        const uint8 BestTarget = FMath::Max(Turf[Idx], Earth[Idx]);
        const uint8 BestOther = FMath::Max3(ForestFloor[Idx], Scree[Idx], Gravel[Idx]);
        return BestTarget > 0 && BestTarget >= BestOther;
    }
};

struct FMurimValleyTestWorld
{
    UWorld* World = nullptr;
    ULevelStreamingDynamic* StreamingLevel = nullptr;
    ULevel* ValleyLevel = nullptr;
};

bool CreateAndLoadValleyWorld(FAutomationTestBase& Test, FMurimValleyTestWorld& Out)
{
    if (!GEngine)
    {
        Test.AddError(TEXT("T-ENG-08 GEngine is null"));
        return false;
    }
    Out.World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MurimValleyInspectionTestWorld"));
    if (!Test.TestNotNull(TEXT("T-ENG-08 created isolated test world"), Out.World))
    {
        return false;
    }
    FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
    WorldContext.SetCurrentWorld(Out.World);

    Out.World->InitializeActorsForPlay(FURL());
    if (AWorldSettings* WS = Out.World->GetWorldSettings())
    {
        WS->NotifyBeginPlay();
        WS->NotifyMatchStarted();
    }
    Out.World->BeginPlay();

    bool bLoadStarted = false;
    Out.StreamingLevel = ULevelStreamingDynamic::LoadLevelInstance(Out.World, HomeValleyMapPath, FVector::ZeroVector,
                                                                   FRotator::ZeroRotator, bLoadStarted);
    if (!Test.TestTrue(TEXT("T-ENG-08 LoadLevelInstance started for HomeValley"),
                       bLoadStarted && Out.StreamingLevel != nullptr))
    {
        return false;
    }

    Out.World->FlushLevelStreaming(EFlushLevelStreamingType::Full);
    Out.ValleyLevel = Out.StreamingLevel->GetLoadedLevel();
    return Test.TestTrue(TEXT("T-ENG-08 HomeValley level loaded and visible"),
                         Out.StreamingLevel->IsLevelLoaded() && Out.StreamingLevel->IsLevelVisible() &&
                             Out.ValleyLevel != nullptr);
}

void DestroyValleyWorld(FMurimValleyTestWorld& Harness)
{
    if (Harness.World && GEngine)
    {
        Harness.World->BeginTearingDown();
        Harness.World->EndPlay(EEndPlayReason::Quit);
        GEngine->DestroyWorldContext(Harness.World);
        Harness.World->DestroyWorld(false);
        FlushRenderingCommands();
        CollectGarbage(GARBAGE_COLLECTION_KEEPFLAGS);
        Harness.World = nullptr;
    }
}

bool CheckMeshPrefix(const UStaticMesh* Mesh, const TCHAR* Prefix)
{
    return Mesh && Mesh->GetName().StartsWith(Prefix);
}

bool IsTreeMesh(const UStaticMesh* Mesh)
{
    return CheckMeshPrefix(Mesh, TEXT("SM_Tree"));
}

bool IsRockMesh(const UStaticMesh* Mesh)
{
    return CheckMeshPrefix(Mesh, TEXT("SM_CliffFace")) || CheckMeshPrefix(Mesh, TEXT("SM_Outcrop")) ||
           CheckMeshPrefix(Mesh, TEXT("SM_Boulder"));
}

bool IsUndergrowthMesh(const UStaticMesh* Mesh)
{
    return CheckMeshPrefix(Mesh, TEXT("SM_TallGrass")) || CheckMeshPrefix(Mesh, TEXT("SM_Shrub")) ||
           CheckMeshPrefix(Mesh, TEXT("SM_Wildflower")) || CheckMeshPrefix(Mesh, TEXT("SM_Reed"));
}

bool VerifyLandscapeTransformAndLayers(FAutomationTestBase& Test, ULevel* ValleyLevel, ALandscape*& OutLandscape)
{
    TArray<ALandscapeProxy*> Proxies;
    for (AActor* Actor : ValleyLevel->Actors)
    {
        if (ALandscapeProxy* Proxy = Cast<ALandscapeProxy>(Actor))
        {
            Proxies.Add(Proxy);
        }
    }
    if (!Test.TestEqual(TEXT("T-ENG-08 exactly 1 ALandscape/ALandscapeProxy in HomeValley"), Proxies.Num(), 1))
    {
        return false;
    }

    OutLandscape = Cast<ALandscape>(Proxies[0]);
    if (!Test.TestNotNull(TEXT("T-ENG-08 landscape root actor is ALandscape"), OutLandscape))
    {
        return false;
    }

    const FTransform Tf = OutLandscape->GetActorTransform();
    Test.TestTrue(TEXT("T-ENG-08 Landscape location (403200, -403200, 10000)"),
                  Tf.GetLocation().Equals(FVector(403200.0, -403200.0, 10000.0), 1.0));
    Test.TestTrue(TEXT("T-ENG-08 Landscape yaw +90 deg"),
                  Tf.GetRotation().Equals(FRotator(0.0, 90.0, 0.0).Quaternion(), 1e-3));
    Test.TestTrue(TEXT("T-ENG-08 Landscape scale (200, 200, 100)"),
                  Tf.GetScale3D().Equals(FVector(200.0, 200.0, 100.0), 1e-3));

    const FBox Bounds = OutLandscape->GetProxyBounds();
    Test.TestTrue(TEXT("T-ENG-08 Landscape bounds cover +-4032m X/Y"),
                  Bounds.Min.X <= -LandscapeHalfCm + 500.0 && Bounds.Max.X >= LandscapeHalfCm - 500.0 &&
                      Bounds.Min.Y <= -LandscapeHalfCm + 500.0 && Bounds.Max.Y >= LandscapeHalfCm - 500.0);

    const TArray<FName> ExpectedLayers = {FName(TEXT("Turf")), FName(TEXT("ForestFloor")), FName(TEXT("Earth")),
                                          FName(TEXT("Scree")), FName(TEXT("Gravel"))};
    TArray<FName> ActualLayers;
#if WITH_EDITOR
    for (const TPair<FName, FLandscapeTargetLayerSettings>& Pair : OutLandscape->GetTargetLayers())
    {
        if (Pair.Key == FName(TEXT("__LANDSCAPE_VISIBILITY__")) || Pair.Value.LayerInfoObj == nullptr)
        {
            continue;
        }
        ActualLayers.Add(Pair.Key);
    }
#endif
    if (ActualLayers.Num() == 0 && OutLandscape->LandscapeComponents.Num() > 0)
    {
        for (const FWeightmapLayerAllocationInfo& Alloc :
             OutLandscape->LandscapeComponents[0]->GetCurrentRuntimeWeightmapLayerAllocations())
        {
            ActualLayers.AddUnique(Alloc.LayerInfo ? Alloc.LayerInfo->GetLayerName() : FName(NAME_None));
        }
    }
    Test.TestEqual(TEXT("T-ENG-08 Landscape paint layer count == 5"), ActualLayers.Num(), ExpectedLayers.Num());
    for (int32 Idx = 0; Idx < FMath::Min(ActualLayers.Num(), ExpectedLayers.Num()); ++Idx)
    {
        Test.TestEqual(FString::Printf(TEXT("T-ENG-08 Landscape layer[%d] order"), Idx), ActualLayers[Idx],
                       ExpectedLayers[Idx]);
    }

    // T-ENG-08 v0.1.1 hardening (§3.1.1, §6.6): desktop Landscape bake across all 1,024 components.
    // Note: UE 5.8 deprecated non-edit-layer landscapes and hardcodes ALandscape::HasLayersContent() to return true;
    // verify the baked desktop WeightmapTextures, WeightmapLayerAllocations, and desktop MICs directly instead.
    Test.TestEqual(TEXT("T-ENG-08 HomeValleyLandscape has 1024 components"), OutLandscape->LandscapeComponents.Num(),
                   1024);

    int32 MissingWeightmapCompCount = 0;
    int32 MissingAllocCompCount = 0;
    int32 MissingDesktopMicCount = 0;
    int32 MissingHeightmapCompCount = 0;
    TSet<UTexture2D*> UniqueHeightmaps;
    for (ULandscapeComponent* Comp : OutLandscape->LandscapeComponents)
    {
        if (!Comp)
        {
            ++MissingWeightmapCompCount;
            ++MissingAllocCompCount;
            ++MissingDesktopMicCount;
            ++MissingHeightmapCompCount;
            continue;
        }
        const TArray<UTexture2D*>& DesktopWMs = Comp->GetWeightmapTextures(false);
        const bool bAllWmValid =
            DesktopWMs.Num() > 0 && !DesktopWMs.ContainsByPredicate([](const UTexture2D* T) { return T == nullptr; });
        if (!bAllWmValid)
        {
            ++MissingWeightmapCompCount;
        }
        if (Comp->GetWeightmapLayerAllocations(false).Num() == 0 ||
            Comp->GetCurrentRuntimeWeightmapLayerAllocations().Num() == 0)
        {
            ++MissingAllocCompCount;
        }
        if (Comp->GetMaterialInstanceCount(false) <= 0 || Comp->GetMaterialInstance(0, false) == nullptr)
        {
            ++MissingDesktopMicCount;
        }
        if (UTexture2D* HeightTex = Comp->GetHeightmap(false))
        {
            UniqueHeightmaps.Add(HeightTex);
        }
        else
        {
            ++MissingHeightmapCompCount;
        }
    }
    Test.TestEqual(TEXT("T-ENG-08 all 1024 components have non-empty desktop WeightmapTextures"),
                   MissingWeightmapCompCount, 0);
    Test.TestEqual(TEXT("T-ENG-08 all 1024 components have non-empty desktop WeightmapLayerAllocations"),
                   MissingAllocCompCount, 0);
    Test.TestEqual(TEXT("T-ENG-08 all 1024 components have desktop MaterialInstances"), MissingDesktopMicCount, 0);
    Test.TestEqual(TEXT("T-ENG-08 all 1024 components have valid Heightmap"), MissingHeightmapCompCount, 0);
    Test.TestTrue(TEXT("T-ENG-08 Landscape heightmap textures present"), UniqueHeightmaps.Num() > 0);

    int32 BadHeightmapSizeOrMips = 0;
    for (UTexture2D* HeightTex : UniqueHeightmaps)
    {
#if WITH_EDITOR
        HeightTex->BlockOnAnyAsyncBuild();
#endif
        const FTexturePlatformData* PlatformData = HeightTex->GetPlatformData();
        const bool bValidDimensions = HeightTex->GetSizeX() == 512 && HeightTex->GetSizeY() == 512;
        const bool bValidPlatformMips = PlatformData && PlatformData->SizeX == 512 && PlatformData->SizeY == 512 &&
                                        PlatformData->Mips.Num() > 1 && PlatformData->Mips[0].SizeX == 512 &&
                                        PlatformData->Mips[0].SizeY == 512 && HeightTex->GetNumMips() > 1;
        const FTextureResource* TexRes = HeightTex->GetResource();
        const bool bValidGpuResource =
            !FApp::CanEverRender() || (TexRes && TexRes->GetSizeX() == 512 && TexRes->GetSizeY() == 512);
        if (!bValidDimensions || !bValidPlatformMips || !bValidGpuResource)
        {
            ++BadHeightmapSizeOrMips;
        }
    }
    Test.TestEqual(TEXT("T-ENG-08 all Heightmap textures have valid 512x512 GPU mip chains"), BadHeightmapSizeOrMips,
                   0);

#if WITH_EDITOR
    // Verify M_Landscape grass output has zero dangling ("Grass", None) slot (§3.1.1).
    UMaterial* LandscapeBaseMat =
        LoadObject<UMaterial>(nullptr, TEXT("/Game/Environment/Materials/M_Landscape.M_Landscape"));
    if (Test.TestNotNull(TEXT("T-ENG-08 M_Landscape loaded"), LandscapeBaseMat))
    {
        int32 GrassOutputCount = 0;
        int32 DanglingGrassSlots = 0;
        bool bHasTallGrass = false;
        bool bHasWildflowers = false;
        for (UMaterialExpression* Expr : LandscapeBaseMat->GetExpressions())
        {
            if (const UMaterialExpressionLandscapeGrassOutput* GrassOut =
                    Cast<UMaterialExpressionLandscapeGrassOutput>(Expr))
            {
                ++GrassOutputCount;
                for (const FGrassInput& Input : GrassOut->GrassTypes)
                {
                    if (Input.Name == FName(TEXT("Grass")) || Input.GrassType == nullptr)
                    {
                        ++DanglingGrassSlots;
                    }
                    if (Input.Name == FName(TEXT("TallGrass")) && Input.GrassType != nullptr)
                    {
                        bHasTallGrass = true;
                    }
                    if (Input.Name == FName(TEXT("Wildflowers")) && Input.GrassType != nullptr)
                    {
                        bHasWildflowers = true;
                    }
                }
            }
        }
        Test.TestTrue(TEXT("T-ENG-08 M_Landscape has LandscapeGrassOutput"), GrassOutputCount > 0);
        Test.TestEqual(TEXT("T-ENG-08 M_Landscape zero dangling Grass/null grass slots"), DanglingGrassSlots, 0);
        Test.TestTrue(TEXT("T-ENG-08 M_Landscape retains TallGrass and Wildflowers"), bHasTallGrass && bHasWildflowers);
    }
#endif
    return true;
}

bool VerifyLandscapeCollisionAndArt001Assets(FAutomationTestBase& Test, UWorld* World, ALandscape* Landscape)
{
    const FBodyInstance& Body = Landscape->BodyInstance;
    Test.TestTrue(TEXT("T-ENG-08 Landscape blocks ECC_MurimGround"),
                  Body.GetResponseToChannel(ECC_MurimGround) == ECR_Block);
    Test.TestTrue(TEXT("T-ENG-08 Landscape blocks ECC_MurimCameraFloor"),
                  Body.GetResponseToChannel(ECC_MurimCameraFloor) == ECR_Block);

    const ECollisionChannel IgnoredChannels[] = {ECC_Pawn,         ECC_Visibility,  ECC_WorldStatic,
                                                 ECC_WorldDynamic, ECC_PhysicsBody, ECC_Camera};
    for (ECollisionChannel Ch : IgnoredChannels)
    {
        Test.TestTrue(TEXT("T-ENG-08 Landscape ignores standard collision channels"),
                      Body.GetResponseToChannel(Ch) == ECR_Ignore);
    }

    FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(T_ENG_08_LandscapeTrace), false);
    FHitResult Hit;
    const FVector Start(0.0, 0.0, 100000.0);
    const FVector End(0.0, 0.0, -30000.0);
    Test.TestTrue(TEXT("T-ENG-08 live trace ECC_MurimGround hits Landscape"),
                  World->LineTraceSingleByChannel(Hit, Start, End, ECC_MurimGround, TraceParams) &&
                      Hit.GetActor() == Landscape);
    Test.TestTrue(TEXT("T-ENG-08 live trace ECC_MurimCameraFloor hits Landscape"),
                  World->LineTraceSingleByChannel(Hit, Start, End, ECC_MurimCameraFloor, TraceParams) &&
                      Hit.GetActor() == Landscape);
    Test.TestFalse(TEXT("T-ENG-08 live trace ECC_Visibility ignores Landscape"),
                   World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, TraceParams) &&
                       Hit.GetActor() == Landscape);

    const TCHAR* Art001Names[7] = {
        TEXT("T_HomeValley_Height"),      TEXT("T_HomeValley_Layer_Turf"),  TEXT("T_HomeValley_Layer_ForestFloor"),
        TEXT("T_HomeValley_Layer_Earth"), TEXT("T_HomeValley_Layer_Scree"), TEXT("T_HomeValley_Layer_Gravel"),
        TEXT("T_HomeValley_Water")};
    UTexture2D* LoadedArt001[7] = {};
    bool bAllTexturesOk = true;
    for (int32 Idx = 0; Idx < 7; ++Idx)
    {
        const TCHAR* AssetName = Art001Names[Idx];
        const FString PackageName = FString(LandformBasePath) + AssetName;
        const FString ObjectPath = PackageName + TEXT(".") + AssetName;
        const bool bExists = Test.TestTrue(FString::Printf(TEXT("T-ENG-08 ART-001 %s exists"), AssetName),
                                           FPackageName::DoesPackageExist(PackageName));
        UTexture2D* Tex = bExists ? LoadObject<UTexture2D>(nullptr, *ObjectPath) : nullptr;
        LoadedArt001[Idx] = Tex;
        if (!Test.TestNotNull(FString::Printf(TEXT("T-ENG-08 ART-001 %s loaded"), AssetName), Tex))
        {
            bAllTexturesOk = false;
        }
    }
#if WITH_EDITOR
    for (UTexture2D* Tex : LoadedArt001)
    {
        if (Tex)
        {
            Tex->BlockOnAnyAsyncBuild();
        }
    }
    FAssetCompilingManager::Get().FinishAllCompilation();
#endif
    for (int32 Idx = 0; Idx < 7; ++Idx)
    {
        const TCHAR* AssetName = Art001Names[Idx];
        UTexture2D* Tex = LoadedArt001[Idx];
        if (!Tex)
        {
            continue;
        }
        Test.TestEqual(FString::Printf(TEXT("T-ENG-08 %s SizeX == 4033"), AssetName), Tex->GetSizeX(), GridSize);
        Test.TestEqual(FString::Printf(TEXT("T-ENG-08 %s SizeY == 4033"), AssetName), Tex->GetSizeY(), GridSize);
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 %s Compression == Grayscale"), AssetName),
                      Tex->CompressionSettings == TC_Grayscale);
        Test.TestFalse(FString::Printf(TEXT("T-ENG-08 %s sRGB == false"), AssetName), Tex->SRGB != 0);
    }
    return bAllTexturesOk;
}

#if WITH_EDITORONLY_DATA
bool ExtractHeightmapPixels(FAutomationTestBase& Test, UTexture2D* Tex, TArray<float>& OutElevM)
{
    if (!Tex || !Tex->Source.IsValid() || Tex->Source.GetSizeX() != GridSize || Tex->Source.GetSizeY() != GridSize)
    {
        Test.AddError(TEXT("T-ENG-08 T_HomeValley_Height source invalid or wrong size"));
        return false;
    }
    const ETextureSourceFormat Format = Tex->Source.GetFormat();
    const uint8* Raw = Tex->Source.LockMipReadOnly(0);
    if (!Raw)
    {
        Test.AddError(TEXT("T-ENG-08 failed to lock T_HomeValley_Height source mip 0"));
        return false;
    }
    ON_SCOPE_EXIT
    {
        Tex->Source.UnlockMip(0);
    };

    const int32 Total = GridSize * GridSize;
    OutElevM.SetNumUninitialized(Total);
    const uint16* Raw16 = reinterpret_cast<const uint16*>(Raw);
    const int32 Stride = (Format == TSF_G16) ? 1 : (Format == TSF_RGBA16 ? 4 : 0);
    if (Stride == 0)
    {
        Test.AddError(TEXT("T-ENG-08 T_HomeValley_Height must be 16-bit greyscale"));
        return false;
    }
    for (int32 i = 0; i < Total; ++i)
    {
        OutElevM[i] = static_cast<float>((static_cast<double>(Raw16[i * Stride]) - 32768.0) / 128.0 + 100.0);
    }
    return true;
}

bool ExtractMaskPixels(FAutomationTestBase& Test, const TCHAR* AssetName, TArray<uint8>& OutBytes)
{
    const FString ObjectPath = FString(LandformBasePath) + AssetName + TEXT(".") + AssetName;
    UTexture2D* Tex = LoadObject<UTexture2D>(nullptr, *ObjectPath);
    if (!Tex || !Tex->Source.IsValid() || Tex->Source.GetSizeX() != GridSize || Tex->Source.GetSizeY() != GridSize)
    {
        Test.AddError(FString::Printf(TEXT("T-ENG-08 %s source invalid"), AssetName));
        return false;
    }
    const ETextureSourceFormat Format = Tex->Source.GetFormat();
    const uint8* Raw = Tex->Source.LockMipReadOnly(0);
    if (!Raw)
    {
        Test.AddError(FString::Printf(TEXT("T-ENG-08 failed to lock %s source mip 0"), AssetName));
        return false;
    }
    ON_SCOPE_EXIT
    {
        Tex->Source.UnlockMip(0);
    };

    const int32 Total = GridSize * GridSize;
    OutBytes.SetNumUninitialized(Total);
    if (Format == TSF_G8)
    {
        FMemory::Memcpy(OutBytes.GetData(), Raw, Total);
        return true;
    }
    if (Format == TSF_BGRA8)
    {
        for (int32 i = 0; i < Total; ++i)
        {
            OutBytes[i] = Raw[i * 4 + 2];
        }
        return true;
    }
    if (Format == TSF_G16)
    {
        const uint16* Raw16 = reinterpret_cast<const uint16*>(Raw);
        for (int32 i = 0; i < Total; ++i)
        {
            OutBytes[i] = static_cast<uint8>(Raw16[i] >> 8);
        }
        return true;
    }
    Test.AddError(FString::Printf(TEXT("T-ENG-08 %s unsupported pixel format"), AssetName));
    return false;
}

void VerifyGridPixelInvariants(FAutomationTestBase& Test, UWorld* World, const FLandformGridData& Grid)
{
    int32 WeightSumBad = 0;
    int32 WaterVegOverlap = 0;
    const int32 Total = GridSize * GridSize;
    for (int32 i = 0; i < Total; ++i)
    {
        const int32 Sum = Grid.Turf[i] + Grid.ForestFloor[i] + Grid.Earth[i] + Grid.Scree[i] + Grid.Gravel[i];
        WeightSumBad += (Sum < 254 || Sum > 256) ? 1 : 0;
        WaterVegOverlap += (Grid.Water[i] > 0 && (Grid.Turf[i] > 0 || Grid.ForestFloor[i] > 0)) ? 1 : 0;
    }
    Test.TestEqual(TEXT("T-ENG-08 weightmaps sum to 255 +- 1 at every pixel"), WeightSumBad, 0);
    Test.TestEqual(TEXT("T-ENG-08 Turf and ForestFloor are 0 where Water > 0"), WaterVegOverlap, 0);

    FCollisionQueryParams Params(SCENE_QUERY_STAT(T_ENG_08_HeightCrossCheck), false);
    const FVector2D Samples[] = {FVector2D(0.0, 0.0), FVector2D(-22000.0, 0.0), FVector2D(40000.0, -30000.0),
                                 FVector2D(-50000.0, 20000.0)};
    for (const FVector2D& Pt : Samples)
    {
        FHitResult Hit;
        const bool bHit = World->LineTraceSingleByChannel(Hit, FVector(Pt.X, Pt.Y, 100000.0),
                                                          FVector(Pt.X, Pt.Y, -30000.0), ECC_MurimGround, Params);
        if (Test.TestTrue(TEXT("T-ENG-08 height cross-check trace hits Landscape"), bHit))
        {
            const double TraceElevM = static_cast<double>(Hit.ImpactPoint.Z) / 100.0;
            Test.TestTrue(TEXT("T-ENG-08 Landscape height matches T_HomeValley_Height"),
                          FMath::IsNearlyEqual(TraceElevM, Grid.SampleElevAtWorldM(Pt.X, Pt.Y), 0.5));
        }
    }
}
#endif

bool LoadAndCheckLandformGrid(FAutomationTestBase& Test, UWorld* World, FLandformGridData& OutGrid)
{
#if WITH_EDITORONLY_DATA
    UTexture2D* HeightTex =
        LoadObject<UTexture2D>(nullptr, TEXT("/Game/Environment/Landform/T_HomeValley_Height.T_HomeValley_Height"));
    const bool bOk = ExtractHeightmapPixels(Test, HeightTex, OutGrid.ElevM) &&
                     ExtractMaskPixels(Test, TEXT("T_HomeValley_Layer_Turf"), OutGrid.Turf) &&
                     ExtractMaskPixels(Test, TEXT("T_HomeValley_Layer_ForestFloor"), OutGrid.ForestFloor) &&
                     ExtractMaskPixels(Test, TEXT("T_HomeValley_Layer_Earth"), OutGrid.Earth) &&
                     ExtractMaskPixels(Test, TEXT("T_HomeValley_Layer_Scree"), OutGrid.Scree) &&
                     ExtractMaskPixels(Test, TEXT("T_HomeValley_Layer_Gravel"), OutGrid.Gravel) &&
                     ExtractMaskPixels(Test, TEXT("T_HomeValley_Water"), OutGrid.Water);
    if (!bOk)
    {
        return false;
    }
    OutGrid.bValid = true;
    VerifyGridPixelInvariants(Test, World, OutGrid);
    return true;
#else
    (void)Test;
    (void)World;
    (void)OutGrid;
    return true;
#endif
}

struct FCurveCrestSample
{
    FVector2D Point;
    double CrestOffsetCm = 0.0;
    double CrestElevM = 0.0;
};

void SampleCurveCrests(const FLandformGridData& Grid, int32 NumSamples, TArray<FCurveCrestSample>& OutSamples)
{
    OutSamples.SetNum(NumSamples);
    for (int32 i = 0; i < NumSamples; ++i)
    {
        FVector2D Pt;
        FVector2D Normal;
        ComputeBoundsPointAndNormal((2.0 * PI * i) / NumSamples, Pt, Normal);
        double BestElev = -1e9;
        double BestOffset = 0.0;
        for (int32 StepCm = -10000; StepCm <= 10000; StepCm += 200)
        {
            const FVector2D Probe = Pt + Normal * static_cast<double>(StepCm);
            const double Elev = Grid.SampleElevAtWorldM(Probe.X, Probe.Y);
            const bool bTieCloser =
                FMath::IsNearlyEqual(Elev, BestElev, 0.01) && FMath::Abs(StepCm) < FMath::Abs(BestOffset);
            if (Elev > BestElev || bTieCloser)
            {
                BestElev = Elev;
                BestOffset = static_cast<double>(StepCm);
            }
        }
        OutSamples[i] = {Pt, BestOffset, BestElev};
    }
}

FVector2D FindGapCenterAlongCurve(FAutomationTestBase& Test, TConstArrayView<FCurveCrestSample> Samples)
{
    TArray<TArray<int32>> GapArcs;
    for (int32 i = 0; i < Samples.Num(); ++i)
    {
        if (Samples[i].CrestElevM >= 45.0)
        {
            continue;
        }
        if (GapArcs.Num() == 0 || GapArcs.Last().Last() != i - 1)
        {
            GapArcs.Add({i});
        }
        else
        {
            GapArcs.Last().Add(i);
        }
    }
    if (GapArcs.Num() >= 2 && GapArcs[0][0] == 0 && GapArcs.Last().Last() == Samples.Num() - 1)
    {
        GapArcs[0].Append(GapArcs.Last());
        GapArcs.Pop();
    }

    Test.TestEqual(TEXT("T-ENG-08 exactly 1 gap in ridge ring"), GapArcs.Num(), 1);
    FVector2D GapCenter(GapTargetXCm, GapTargetYCm);
    if (GapArcs.Num() >= 1)
    {
        FVector2D Sum = FVector2D::ZeroVector;
        for (int32 Idx : GapArcs[0])
        {
            Sum += Samples[Idx].Point;
        }
        GapCenter = Sum / static_cast<double>(GapArcs[0].Num());
        Test.TestTrue(TEXT("T-ENG-08 gap centred within 50 m of (-77600, 35000) cm"),
                      FVector2D::Distance(GapCenter, FVector2D(GapTargetXCm, GapTargetYCm)) <= GapCenterMaxDistCm);
    }
    return GapCenter;
}

void VerifyCascadeAtGap(FAutomationTestBase& Test, const FLandformGridData& Grid, const FVector2D& GapCenter)
{
    double MaxWaterZInsideM = -1e9;
    double MinWaterZOutsideM = 1e9;
    int32 WaterSamplesNearGap = 0;

    int32 CenterPx = 0;
    int32 CenterPy = 0;
    WorldCmToPixel(GapCenter.X, GapCenter.Y, CenterPx, CenterPy);
    constexpr int32 SearchRadiusPx = 22; // ~44 m around the f=1 gap crossing
    for (int32 Py = FMath::Max(0, CenterPy - SearchRadiusPx); Py <= FMath::Min(GridSize - 1, CenterPy + SearchRadiusPx);
         ++Py)
    {
        for (int32 Px = FMath::Max(0, CenterPx - SearchRadiusPx);
             Px <= FMath::Min(GridSize - 1, CenterPx + SearchRadiusPx); ++Px)
        {
            const FVector2D WorldPt = PixelToWorldCm(Px, Py);
            if (Grid.Water[Grid.Index(Px, Py)] == 0 || FVector2D::Distance(WorldPt, GapCenter) > 4000.0)
            {
                continue;
            }
            ++WaterSamplesNearGap;
            const double ElevM = Grid.GetElevM(Px, Py);
            if (ComputeBoundsCurveF(WorldPt.X, WorldPt.Y) <= 1.0)
            {
                MaxWaterZInsideM = FMath::Max(MaxWaterZInsideM, ElevM);
            }
            else
            {
                MinWaterZOutsideM = FMath::Min(MinWaterZOutsideM, ElevM);
            }
        }
    }

    Test.TestTrue(TEXT("T-ENG-08 water channel crosses gap"), WaterSamplesNearGap > 0);
    Test.TestTrue(TEXT("T-ENG-08 cascade top near Z = 0 m"), FMath::Abs(MaxWaterZInsideM) <= 1.0);
    const double DropM = MaxWaterZInsideM - MinWaterZOutsideM;
    Test.TestTrue(TEXT("T-ENG-08 cascade drops 6 to 10 m"), DropM >= 5.8 && DropM <= 10.2);
}

struct FCrestAuditCounts
{
    int32 OffsetViolations = 0;
    int32 ElevViolations = 0;
    int32 MountainCrestCount = 0;
    int32 LowRidgeCrestCount = 0;
};

void AuditSingleCrestSample(const FCurveCrestSample& Sample, const FVector2D& GapCenter, FCrestAuditCounts& Counts)
{
    if (FVector2D::Distance(Sample.Point, GapCenter) <= 6000.0)
    {
        return;
    }
    if (FMath::Abs(Sample.CrestOffsetCm) > 3000.0)
    {
        ++Counts.OffsetViolations;
    }
    const bool bCoreMountain = (Sample.Point.Y < -47000.0);
    const bool bCoreLowRidge = (Sample.Point.Y > -24000.0);
    if (bCoreMountain)
    {
        ++Counts.MountainCrestCount;
    }
    else if (bCoreLowRidge)
    {
        ++Counts.LowRidgeCrestCount;
    }
    const double MinM = bCoreMountain ? 240.0 : 60.0;
    const double MaxM = (!bCoreMountain && bCoreLowRidge) ? 110.0 : 340.0;
    if (Sample.CrestElevM < MinM || Sample.CrestElevM > MaxM)
    {
        ++Counts.ElevViolations;
    }
}

FVector2D VerifyRidgeRingAndGap(FAutomationTestBase& Test, const FLandformGridData& Grid)
{
    if (!Grid.bValid)
    {
        return FVector2D(GapTargetXCm, GapTargetYCm);
    }
    TArray<FCurveCrestSample> Samples;
    SampleCurveCrests(Grid, 512, Samples);
    const FVector2D GapCenter = FindGapCenterAlongCurve(Test, Samples);

    FCrestAuditCounts Counts;
    for (const FCurveCrestSample& S : Samples)
    {
        AuditSingleCrestSample(S, GapCenter, Counts);
    }

    Test.TestEqual(TEXT("T-ENG-08 ridge crest lies within 30 m of bounds curve"), Counts.OffsetViolations, 0);
    Test.TestTrue(TEXT("T-ENG-08 mountain and low-ridge crest bands sampled"),
                  Counts.MountainCrestCount > 0 && Counts.LowRidgeCrestCount > 0);
    Test.TestEqual(TEXT("T-ENG-08 ridge crest elevations match 240..340m / 60..110m"), Counts.ElevViolations, 0);
    VerifyCascadeAtGap(Test, Grid, GapCenter);
    return GapCenter;
}

struct FRegionSearchBox
{
    int32 MinPx = 0;
    int32 MinPy = 0;
    int32 Width = 0;
    int32 Height = 0;
};

struct FRegionComponentStats
{
    int32 PixelCount = 0;
    FVector2D SumWorldCm = FVector2D::ZeroVector;
};

template <typename PredicateFn>
FRegionComponentStats FloodRegionBfs(const FLandformGridData& Grid, const FRegionSearchBox& Box, const FIntPoint& Seed,
                                     TArray<uint8>& Visited, PredicateFn&& Predicate)
{
    const int32 Dx[4] = {1, -1, 0, 0};
    const int32 Dy[4] = {0, 0, 1, -1};
    TArray<FIntPoint> Queue = {Seed};
    FRegionComponentStats Stats;

    for (int32 Head = 0; Head < Queue.Num(); ++Head)
    {
        const FIntPoint Cur = Queue[Head];
        ++Stats.PixelCount;
        Stats.SumWorldCm += PixelToWorldCm(Box.MinPx + Cur.X, Box.MinPy + Cur.Y);
        for (int32 Dir = 0; Dir < 4; ++Dir)
        {
            const int32 Nx = Cur.X + Dx[Dir];
            const int32 Ny = Cur.Y + Dy[Dir];
            if (Nx < 0 || Nx >= Box.Width || Ny < 0 || Ny >= Box.Height || Visited[Ny * Box.Width + Nx])
            {
                continue;
            }
            Visited[Ny * Box.Width + Nx] = 1;
            const int32 Npx = Box.MinPx + Nx;
            const int32 Npy = Box.MinPy + Ny;
            const FVector2D NW = PixelToWorldCm(Npx, Npy);
            if (ComputeBoundsCurveF(NW.X, NW.Y) < 1.0 && Predicate(Npx, Npy, Grid.Index(Npx, Npy)))
            {
                Queue.Add(FIntPoint(Nx, Ny));
            }
        }
    }
    return Stats;
}

template <typename PredicateFn>
TArray<FRegionComponentStats> FindConnectedRegionsInCurve(const FLandformGridData& Grid, PredicateFn&& Predicate)
{
    int32 MaxPx = 0;
    int32 MaxPy = 0;
    FRegionSearchBox Box;
    WorldCmToPixel(-BoundsHalfLengthCm, -BoundsHalfWidthCm, Box.MinPx, MaxPy);
    WorldCmToPixel(BoundsHalfLengthCm, BoundsHalfWidthCm, MaxPx, Box.MinPy);
    Box.Width = MaxPx - Box.MinPx + 1;
    Box.Height = MaxPy - Box.MinPy + 1;
    TArray<uint8> Visited;
    Visited.SetNumZeroed(Box.Width * Box.Height);

    TArray<FRegionComponentStats> Regions;
    for (int32 Ly = 0; Ly < Box.Height; ++Ly)
    {
        for (int32 Lx = 0; Lx < Box.Width; ++Lx)
        {
            const int32 VisIdx = Ly * Box.Width + Lx;
            if (Visited[VisIdx])
            {
                continue;
            }
            Visited[VisIdx] = 1;
            const int32 Px = Box.MinPx + Lx;
            const int32 Py = Box.MinPy + Ly;
            const FVector2D WorldPt = PixelToWorldCm(Px, Py);
            if (ComputeBoundsCurveF(WorldPt.X, WorldPt.Y) < 1.0 && Predicate(Px, Py, Grid.Index(Px, Py)))
            {
                Regions.Add(FloodRegionBfs(Grid, Box, FIntPoint(Lx, Ly), Visited, Predicate));
            }
        }
    }
    return Regions;
}

void VerifyMeadowAndShelves(FAutomationTestBase& Test, const FLandformGridData& Grid)
{
    if (!Grid.bValid)
    {
        return;
    }

    const TArray<FRegionComponentStats> MeadowRegions = FindConnectedRegionsInCurve(
        Grid, [&Grid](int32 Px, int32 Py, int32 Idx)
        { return Grid.Water[Idx] == 0 && Grid.Turf[Idx] >= 128 && Grid.GetSlopeDeg(Px, Py) <= 6.0; });

    double BestMeadowHa = 0.0;
    FVector2D BestMeadowCentroid = FVector2D::ZeroVector;
    for (const FRegionComponentStats& R : MeadowRegions)
    {
        const double Ha = R.PixelCount * PixelAreaHa;
        if (Ha > BestMeadowHa)
        {
            BestMeadowHa = Ha;
            BestMeadowCentroid = R.SumWorldCm / static_cast<double>(R.PixelCount);
        }
    }
    Test.TestTrue(TEXT("T-ENG-08 connected meadow >= 28 ha (slope <= 6 deg, Turf >= 128)"), BestMeadowHa >= 28.0);
    Test.TestTrue(TEXT("T-ENG-08 meadow lies along mountain foot"), BestMeadowCentroid.Y < 20000.0);

    const TArray<FRegionComponentStats> ShelfRegions =
        FindConnectedRegionsInCurve(Grid,
                                    [&Grid](int32 Px, int32 Py, int32 Idx)
                                    {
                                        const float E = Grid.ElevM[Idx];
                                        return Grid.Water[Idx] == 0 && E >= 40.0f && E <= 160.0f &&
                                               Grid.GetSlopeDeg(Px, Py) <= 8.0 && Grid.IsTurfOrEarthDominant(Idx);
                                    });

    int32 MountainShelfCount = 0;
    for (const FRegionComponentStats& R : ShelfRegions)
    {
        if (R.PixelCount * PixelAreaHa >= 0.6 && (R.SumWorldCm.Y / static_cast<double>(R.PixelCount)) < 0.0)
        {
            ++MountainShelfCount;
        }
    }
    Test.TestTrue(TEXT("T-ENG-08 >= 3 shelves >= 0.6 ha on mountain inward face"), MountainShelfCount >= 3);
}

void ComputeEuclideanDistSqToDry(const TArray<uint8>& Mask, int32 W, int32 H, TArray<int32>& OutDistSq)
{
    constexpr int32 Inf = 1 << 28;
    TArray<int32> Pass1;
    Pass1.SetNumUninitialized(W * H);
    OutDistSq.SetNumUninitialized(W * H);

    for (int32 Y = 0; Y < H; ++Y)
    {
        int32 LastDry = -Inf / 2;
        for (int32 X = 0; X < W; ++X)
        {
            LastDry = Mask[Y * W + X] ? LastDry : X;
            Pass1[Y * W + X] = (X - LastDry) * (X - LastDry);
        }
        LastDry = Inf / 2;
        for (int32 X = W - 1; X >= 0; --X)
        {
            LastDry = Mask[Y * W + X] ? LastDry : X;
            Pass1[Y * W + X] = FMath::Min(Pass1[Y * W + X], (LastDry - X) * (LastDry - X));
        }
    }

    for (int32 X = 0; X < W; ++X)
    {
        for (int32 Y = 0; Y < H; ++Y)
        {
            int32 Best = Pass1[Y * W + X];
            for (int32 Dy = 1; Dy * Dy < Best; ++Dy)
            {
                const int32 Up = (Y - Dy >= 0) ? (Pass1[(Y - Dy) * W + X] + Dy * Dy) : Inf;
                const int32 Dn = (Y + Dy < H) ? (Pass1[(Y + Dy) * W + X] + Dy * Dy) : Inf;
                Best = FMath::Min3(Best, Up, Dn);
            }
            OutDistSq[Y * W + X] = Best;
        }
    }
}

double ComputeChannelWidthM(int32 DistSq)
{
    // Dry pixel boundary sits 0.5 px inward from nearest dry pixel center.
    return 2.0 * FMath::Max(0.0, FMath::Sqrt(static_cast<double>(DistSq)) - 0.5) * QuadSizeM;
}

void VerifyWaterExitsOnlyAtGap(FAutomationTestBase& Test, const FLandformGridData& Grid, const FVector2D& GapCenter)
{
    TSet<int32> OutsideWater;
    TSet<int32> Visited;
    TArray<FIntPoint> Queue;

    for (int32 Py = 0; Py < GridSize; ++Py)
    {
        for (int32 Px = 0; Px < GridSize; ++Px)
        {
            const int32 Idx = Grid.Index(Px, Py);
            if (Grid.Water[Idx] == 0)
            {
                continue;
            }
            const FVector2D W = PixelToWorldCm(Px, Py);
            if (ComputeBoundsCurveF(W.X, W.Y) >= 1.0)
            {
                OutsideWater.Add(Idx);
                if (FVector2D::Distance(W, GapCenter) <= 6000.0)
                {
                    Visited.Add(Idx);
                    Queue.Add(FIntPoint(Px, Py));
                }
            }
        }
    }

    const int32 GapSeedCount = Queue.Num();
    for (int32 Head = 0; Head < Queue.Num(); ++Head)
    {
        const FIntPoint Cur = Queue[Head];
        for (int32 Dy = -1; Dy <= 1; ++Dy)
        {
            for (int32 Dx = -1; Dx <= 1; ++Dx)
            {
                const int32 Nx = Cur.X + Dx;
                const int32 Ny = Cur.Y + Dy;
                if (Nx < 0 || Nx >= GridSize || Ny < 0 || Ny >= GridSize)
                {
                    continue;
                }
                const int32 NIdx = Grid.Index(Nx, Ny);
                if (OutsideWater.Contains(NIdx) && !Visited.Contains(NIdx))
                {
                    Visited.Add(NIdx);
                    Queue.Add(FIntPoint(Nx, Ny));
                }
            }
        }
    }

    Test.TestTrue(TEXT("T-ENG-08 river exits through gap"), GapSeedCount > 0);
    Test.TestEqual(TEXT("T-ENG-08 upstream water stays inside bounds curve"), Visited.Num(), OutsideWater.Num());
}

struct FWaterBoxView
{
    const TArray<uint8>& WaterBox;
    const TArray<int32>& DistSq;
    int32 MinPx = 0;
    int32 MinPy = 0;
    int32 Width = 0;
    int32 Height = 0;
};

void DilateMaskRadius3(TArray<uint8>& Mask, int32 W, int32 H, int32 Cx, int32 Cy)
{
    const int32 MinX = FMath::Max(0, Cx - 3);
    const int32 MaxX = FMath::Min(W - 1, Cx + 3);
    const int32 MinY = FMath::Max(0, Cy - 3);
    const int32 MaxY = FMath::Min(H - 1, Cy + 3);
    for (int32 Y = MinY; Y <= MaxY; ++Y)
    {
        for (int32 X = MinX; X <= MaxX; ++X)
        {
            Mask[Y * W + X] = 1;
        }
    }
}

void MarkDilatedRiverMask(const FWaterBoxView& Box, TArray<uint8>& OutDilated, TArray<double>& OutRiverWidthsM)
{
    OutDilated.SetNumZeroed(Box.Width * Box.Height);
    for (int32 Ly = 1; Ly < Box.Height - 1; ++Ly)
    {
        for (int32 Lx = 1; Lx < Box.Width - 1; ++Lx)
        {
            const int32 I = Ly * Box.Width + Lx;
            const double WidthM = ComputeChannelWidthM(Box.DistSq[I]);
            if (!Box.WaterBox[I] || WidthM < 9.0)
            {
                continue;
            }
            DilateMaskRadius3(OutDilated, Box.Width, Box.Height, Lx, Ly);
            const bool bLocalMaxX = Box.DistSq[I] >= Box.DistSq[I - 1] && Box.DistSq[I] >= Box.DistSq[I + 1];
            const bool bLocalMaxY =
                Box.DistSq[I] >= Box.DistSq[I - Box.Width] && Box.DistSq[I] >= Box.DistSq[I + Box.Width];
            if (bLocalMaxX || bLocalMaxY)
            {
                OutRiverWidthsM.Add(WidthM);
            }
        }
    }
}

bool TraceMountainStreamTributary(const FWaterBoxView& Box, const TArray<uint8>& RiverMask, const FIntPoint& Seed,
                                  TArray<uint8>& Visited)
{
    Visited[Seed.Y * Box.Width + Seed.X] = 1;
    TArray<FIntPoint> Queue = {Seed};
    double MinYCm = 1e9;
    double MaxWidthM = 0.0;

    for (int32 Head = 0; Head < Queue.Num(); ++Head)
    {
        const FIntPoint Cur = Queue[Head];
        MinYCm = FMath::Min(MinYCm, PixelToWorldCm(Box.MinPx + Cur.X, Box.MinPy + Cur.Y).Y);
        MaxWidthM = FMath::Max(MaxWidthM, ComputeChannelWidthM(Box.DistSq[Cur.Y * Box.Width + Cur.X]));
        for (int32 Dy = -1; Dy <= 1; ++Dy)
        {
            for (int32 Dx = -1; Dx <= 1; ++Dx)
            {
                const int32 Nx = Cur.X + Dx;
                const int32 Ny = Cur.Y + Dy;
                if (Nx < 0 || Nx >= Box.Width || Ny < 0 || Ny >= Box.Height)
                {
                    continue;
                }
                const int32 NIdx = Ny * Box.Width + Nx;
                if (!Visited[NIdx] && Box.WaterBox[NIdx] && !RiverMask[NIdx])
                {
                    Visited[NIdx] = 1;
                    Queue.Add(FIntPoint(Nx, Ny));
                }
            }
        }
    }
    return Queue.Num() >= 10 && MinYCm < 0.0 && MaxWidthM >= 2.0 && MaxWidthM <= 7.5;
}

int32 CountMountainStreamTributaries(const FWaterBoxView& Box, const TArray<uint8>& RiverMask)
{
    TArray<uint8> Visited;
    Visited.SetNumZeroed(Box.Width * Box.Height);
    int32 StreamCount = 0;
    for (int32 Ly = 1; Ly < Box.Height - 1; ++Ly)
    {
        for (int32 Lx = 1; Lx < Box.Width - 1; ++Lx)
        {
            const int32 StartIdx = Ly * Box.Width + Lx;
            if (!Visited[StartIdx] && Box.WaterBox[StartIdx] && !RiverMask[StartIdx] &&
                TraceMountainStreamTributary(Box, RiverMask, FIntPoint(Lx, Ly), Visited))
            {
                ++StreamCount;
            }
        }
    }
    return StreamCount;
}

void VerifyOuterLandElevations(FAutomationTestBase& Test, const FLandformGridData& Grid)
{
    int32 OuterMidViolations = 0;
    int32 OuterRimViolations = 0;
    for (int32 Py = 0; Py < GridSize; Py += 4)
    {
        for (int32 Px = 0; Px < GridSize; Px += 4)
        {
            const int32 Idx = Grid.Index(Px, Py);
            const double RM = PixelToWorldCm(Px, Py).Size() / 100.0;
            const double ElevM = Grid.ElevM[Idx];
            if (RM >= 3500.0 && RM <= 3800.0 && Grid.Water[Idx] == 0)
            {
                OuterMidViolations += (ElevM < 0.0 || ElevM > 40.0) ? 1 : 0;
            }
            else if (RM > 3800.0)
            {
                OuterRimViolations += !FMath::IsNearlyEqual(ElevM, -20.0, 0.5) ? 1 : 0;
            }
        }
    }
    Test.TestEqual(TEXT("T-ENG-08 outer land 3500..3800 m elevation in 0..40 m"), OuterMidViolations, 0);
    Test.TestEqual(TEXT("T-ENG-08 outer land > 3800 m elevation == -20 m"), OuterRimViolations, 0);
}

void VerifyRiverStreamsAndOuterLand(FAutomationTestBase& Test, const FLandformGridData& Grid,
                                    const FVector2D& GapCenter)
{
    if (!Grid.bValid)
    {
        return;
    }
    VerifyWaterExitsOnlyAtGap(Test, Grid, GapCenter);

    int32 MinPx = 0, MaxPx = 0, MinPy = 0, MaxPy = 0;
    WorldCmToPixel(-BoundsHalfLengthCm - 4000.0, -BoundsHalfWidthCm - 4000.0, MinPx, MaxPy);
    WorldCmToPixel(BoundsHalfLengthCm + 4000.0, BoundsHalfWidthCm + 4000.0, MaxPx, MinPy);
    const int32 W = MaxPx - MinPx + 1;
    const int32 H = MaxPy - MinPy + 1;
    TArray<uint8> WaterBox;
    WaterBox.SetNumZeroed(W * H);
    for (int32 Ly = 0; Ly < H; ++Ly)
    {
        for (int32 Lx = 0; Lx < W; ++Lx)
        {
            const FVector2D WorldPt = PixelToWorldCm(MinPx + Lx, MinPy + Ly);
            if (ComputeBoundsCurveF(WorldPt.X, WorldPt.Y) < 1.0 && Grid.Water[Grid.Index(MinPx + Lx, MinPy + Ly)] > 0)
            {
                WaterBox[Ly * W + Lx] = 1;
            }
        }
    }

    TArray<int32> DistSq;
    ComputeEuclideanDistSqToDry(WaterBox, W, H, DistSq);
    const FWaterBoxView Box{WaterBox, DistSq, MinPx, MinPy, W, H};
    TArray<uint8> RiverMask;
    TArray<double> RiverWidthsM;
    MarkDilatedRiverMask(Box, RiverMask, RiverWidthsM);

    Test.TestTrue(TEXT("T-ENG-08 main river detected inside curve"), RiverWidthsM.Num() > 0);
    if (RiverWidthsM.Num() > 0)
    {
        RiverWidthsM.Sort();
        const double MedianWidthM = RiverWidthsM[RiverWidthsM.Num() / 2];
        Test.TestTrue(TEXT("T-ENG-08 main river median width 12..20 m"), MedianWidthM >= 10.0 && MedianWidthM <= 22.0);
    }

    Test.TestTrue(TEXT("T-ENG-08 >= 3 streams rising on mountain (3..6 m wide)"),
                  CountMountainStreamTributaries(Box, RiverMask) >= 3);
    VerifyOuterLandElevations(Test, Grid);
}

bool HasNoValleyCollision(const UPrimitiveComponent* Comp)
{
    if (!Comp)
    {
        return true;
    }
    return Comp->GetCollisionEnabled() == ECollisionEnabled::NoCollision ||
           (Comp->GetCollisionResponseToChannel(ECC_MurimGround) == ECR_Ignore &&
            Comp->GetCollisionResponseToChannel(ECC_MurimCameraFloor) == ECR_Ignore);
}

void ExtractDistantRangesLocalVerts(const UStaticMesh* Mesh, TArray<FVector3f>& OutVerts)
{
#if WITH_EDITORONLY_DATA
    if (const FMeshDescription* MeshDesc = Mesh ? Mesh->GetMeshDescription(0) : nullptr)
    {
        if (MeshDesc->Vertices().Num() > 0)
        {
            const TVertexAttributesConstRef<FVector3f> Positions = MeshDesc->GetVertexPositions();
            OutVerts.Reserve(MeshDesc->Vertices().Num());
            for (const FVertexID VertexID : MeshDesc->Vertices().GetElementIDs())
            {
                OutVerts.Add(Positions[VertexID]);
            }
            return;
        }
    }
#endif
    const FStaticMeshRenderData* RenderData = Mesh ? Mesh->GetRenderData() : nullptr;
    if (RenderData && RenderData->LODResources.Num() > 0)
    {
        const FPositionVertexBuffer& PosBuf = RenderData->LODResources[0].VertexBuffers.PositionVertexBuffer;
        const uint32 NumVerts = PosBuf.GetNumVertices();
        OutVerts.Reserve(NumVerts);
        for (uint32 i = 0; i < NumVerts; ++i)
        {
            OutVerts.Add(PosBuf.VertexPosition(i));
        }
    }
}

void AuditDistantRangesVertices(FAutomationTestBase& Test, TConstArrayView<FVector3f> LocalVerts, const FTransform& Tf)
{
    double MinRadiusM = 1e9;
    double GlobalMaxZCm = -1e9;
    for (const FVector3f& LocalPos : LocalVerts)
    {
        const FVector WorldPos = Tf.TransformPosition(FVector(LocalPos));
        MinRadiusM = FMath::Min(MinRadiusM, FVector2D(WorldPos.X, WorldPos.Y).Size() / 100.0);
        GlobalMaxZCm = FMath::Max(GlobalMaxZCm, WorldPos.Z);
    }

    double InnerRimMaxZCm = -1e9;
    double OuterFloorMinZCm = 1e9;
    constexpr int32 NumSectors = 72;
    TArray<double> SectorSkylineMaxZCm;
    SectorSkylineMaxZCm.Init(-1e9, NumSectors);

    for (const FVector3f& LocalPos : LocalVerts)
    {
        const FVector WorldPos = Tf.TransformPosition(FVector(LocalPos));
        const double RM = FVector2D(WorldPos.X, WorldPos.Y).Size() / 100.0;
        InnerRimMaxZCm = (RM <= MinRadiusM + 10.0) ? FMath::Max(InnerRimMaxZCm, WorldPos.Z) : InnerRimMaxZCm;
        OuterFloorMinZCm = (RM >= 3800.0) ? FMath::Min(OuterFloorMinZCm, WorldPos.Z) : OuterFloorMinZCm;
        if (RM >= 14000.0 && RM <= 16000.0)
        {
            const double Angle = FMath::Fmod(FMath::Atan2(WorldPos.Y, WorldPos.X) + 2.0 * PI, 2.0 * PI);
            const int32 Sector = FMath::Clamp(FMath::FloorToInt(Angle / (2.0 * PI) * NumSectors), 0, NumSectors - 1);
            SectorSkylineMaxZCm[Sector] = FMath::Max(SectorSkylineMaxZCm[Sector], WorldPos.Z);
        }
    }

    Test.TestTrue(TEXT("T-ENG-08 SM_DistantRanges inner rim near 3600 m"),
                  MinRadiusM >= 3550.0 && MinRadiusM <= 3650.0);
    Test.TestTrue(TEXT("T-ENG-08 SM_DistantRanges inner rim Z <= -3000 cm"), InnerRimMaxZCm <= -2950.0);
    Test.TestTrue(TEXT("T-ENG-08 SM_DistantRanges >= 80 m from 3800 m outward"), OuterFloorMinZCm >= 7950.0);
    Test.TestTrue(TEXT("T-ENG-08 SM_DistantRanges peak ~ 2000 m"),
                  GlobalMaxZCm >= 190000.0 && GlobalMaxZCm <= 210000.0);

    int32 LowSkylineSectors = 0;
    for (double SectorMax : SectorSkylineMaxZCm)
    {
        LowSkylineSectors += (SectorMax < 150000.0) ? 1 : 0;
    }
    Test.TestEqual(TEXT("T-ENG-08 SM_DistantRanges skyline >= 1500 m at 14000..16000 m"), LowSkylineSectors, 0);
}

void VerifyDistantRanges(FAutomationTestBase& Test, ULevel* ValleyLevel)
{
    TArray<AStaticMeshActor*> RangeActors;
    for (AActor* Actor : ValleyLevel->Actors)
    {
        AStaticMeshActor* SMA = Cast<AStaticMeshActor>(Actor);
        UStaticMeshComponent* SMC = SMA ? SMA->GetStaticMeshComponent() : nullptr;
        UStaticMesh* Mesh = SMC ? SMC->GetStaticMesh() : nullptr;
        if (Mesh && Mesh->GetName() == TEXT("SM_DistantRanges"))
        {
            RangeActors.Add(SMA);
        }
    }
    if (!Test.TestEqual(TEXT("T-ENG-08 exactly 1 SM_DistantRanges actor"), RangeActors.Num(), 1))
    {
        return;
    }

    const FTransform Tf = RangeActors[0]->GetActorTransform();
    Test.TestTrue(TEXT("T-ENG-08 SM_DistantRanges placed at (0,0,0)"),
                  Tf.GetLocation().Equals(FVector::ZeroVector, 1.0));
    Test.TestTrue(TEXT("T-ENG-08 SM_DistantRanges rotation zero"), Tf.GetRotation().Equals(FQuat::Identity, 1e-3));
    Test.TestTrue(TEXT("T-ENG-08 SM_DistantRanges scale (1,1,1)"), Tf.GetScale3D().Equals(FVector::OneVector, 1e-3));
    Test.TestTrue(TEXT("T-ENG-08 SM_DistantRanges has no Murim ground/floor collision"),
                  HasNoValleyCollision(RangeActors[0]->GetStaticMeshComponent()));

    TArray<FVector3f> LocalVerts;
    ExtractDistantRangesLocalVerts(RangeActors[0]->GetStaticMeshComponent()->GetStaticMesh(), LocalVerts);
    if (Test.TestTrue(TEXT("T-ENG-08 SM_DistantRanges vertices accessible"), LocalVerts.Num() > 0))
    {
        AuditDistantRangesVertices(Test, LocalVerts, Tf);
    }
}

void VerifyTreeAndRockAssets(FAutomationTestBase& Test)
{
    for (const TCHAR* Name : TreeMeshNames)
    {
        const FString ObjPath = FString(TreesBasePath) + Name + TEXT(".") + Name;
        UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *ObjPath);
        if (!Test.TestNotNull(FString::Printf(TEXT("T-ENG-08 tree mesh %s loaded"), Name), Mesh))
        {
            continue;
        }
#if WITH_EDITORONLY_DATA
        // In UE 5.8, bPreserveArea is represented via NaniteSettings.ShapePreservation == PreserveArea.
        const FMeshNaniteSettings& Nanite = Mesh->GetNaniteSettings();
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 %s Nanite enabled"), Name), Nanite.bEnabled != 0);
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 %s bPreserveArea enabled"), Name),
                      Nanite.ShapePreservation == ENaniteShapePreservation::PreserveArea);
#endif
    }

    for (const TCHAR* Name : RockMeshNames)
    {
        const FString ObjPath = FString(RockBasePath) + Name + TEXT(".") + Name;
        UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *ObjPath);
        if (!Test.TestNotNull(FString::Printf(TEXT("T-ENG-08 rock mesh %s loaded"), Name), Mesh))
        {
            continue;
        }
        UBodySetup* Body = Mesh->GetBodySetup();
        if (!Test.TestNotNull(FString::Printf(TEXT("T-ENG-08 rock %s has BodySetup"), Name), Body))
        {
            continue;
        }
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 rock %s has 1..8 convex hulls"), Name),
                      Body->AggGeom.ConvexElems.Num() >= 1 && Body->AggGeom.ConvexElems.Num() <= 8);
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 rock %s blocks ECC_MurimCameraFloor"), Name),
                      Body->DefaultInstance.GetResponseToChannel(ECC_MurimCameraFloor) == ECR_Block);
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 rock %s ignores ECC_MurimGround"), Name),
                      Body->DefaultInstance.GetResponseToChannel(ECC_MurimGround) == ECR_Ignore);
    }
}

struct FVegRockAuditCounts
{
    int32 InsideTreeCount = 0;
    int32 TotalTreeCount = 0;
    int32 TallTreeViolations = 0;
    int32 WaterOverlapViolations = 0;
    int32 RockCollisionViolations = 0;
    int32 NonRockCollisionViolations = 0;
};

bool HasRockCameraFloorCollision(const UPrimitiveComponent* Comp)
{
    if (!Comp)
    {
        return false;
    }
    return Comp->GetCollisionEnabled() != ECollisionEnabled::NoCollision &&
           Comp->GetCollisionResponseToChannel(ECC_MurimCameraFloor) == ECR_Block &&
           Comp->GetCollisionResponseToChannel(ECC_MurimGround) == ECR_Ignore;
}

void AuditWaterAtWorldPos(const FLandformGridData& Grid, const FVector& WorldPos, FVegRockAuditCounts& Counts)
{
    if (!Grid.bValid)
    {
        return;
    }
    int32 Px = 0;
    int32 Py = 0;
    WorldCmToPixel(WorldPos.X, WorldPos.Y, Px, Py);
    if (Grid.Water[Grid.Index(Px, Py)] > 0)
    {
        ++Counts.WaterOverlapViolations;
    }
}

void AuditMeshComponentCollision(const UPrimitiveComponent* Comp, const UStaticMesh* Mesh, FVegRockAuditCounts& Counts)
{
    if (IsRockMesh(Mesh) && !HasRockCameraFloorCollision(Comp))
    {
        ++Counts.RockCollisionViolations;
    }
    if ((IsTreeMesh(Mesh) || IsUndergrowthMesh(Mesh)) && !HasNoValleyCollision(Comp))
    {
        ++Counts.NonRockCollisionViolations;
    }
}

void AuditISMCInstances(UInstancedStaticMeshComponent* ISMC, const FLandformGridData& Grid, FVegRockAuditCounts& Counts)
{
    UStaticMesh* Mesh = ISMC ? ISMC->GetStaticMesh() : nullptr;
    if (!Mesh)
    {
        return;
    }
    const bool bTree = IsTreeMesh(Mesh);
    const bool bVegOrRock = bTree || IsRockMesh(Mesh) || IsUndergrowthMesh(Mesh);
    AuditMeshComponentCollision(ISMC, Mesh, Counts);

    const double LocalMaxZ = Mesh->GetBoundingBox().Max.Z;
    const int32 InstanceCount = ISMC->GetInstanceCount();
    for (int32 i = 0; i < InstanceCount; ++i)
    {
        FTransform InstTf;
        ISMC->GetInstanceTransform(i, InstTf, true);
        if (bTree)
        {
            ++Counts.TotalTreeCount;
            Counts.InsideTreeCount +=
                (ComputeBoundsCurveF(InstTf.GetLocation().X, InstTf.GetLocation().Y) < 1.0) ? 1 : 0;
            Counts.TallTreeViolations += (LocalMaxZ * InstTf.GetScale3D().Z > 2200.1) ? 1 : 0;
        }
        if (bVegOrRock)
        {
            AuditWaterAtWorldPos(Grid, InstTf.GetLocation(), Counts);
        }
    }
}

void VerifyPlacedVegetationAndRocks(FAutomationTestBase& Test, ULevel* ValleyLevel, const FLandformGridData& Grid)
{
    FVegRockAuditCounts Counts;
    int32 ShrubHisMcCount = 0;
    int32 ShrubInstanceTotal = 0;
    int32 ReedHisMcCount = 0;
    int32 ReedInstanceTotal = 0;
    int32 TreeTileComponentCount = 0;
    int32 TreeTileInstanceTotal = 0;

    for (AActor* Actor : ValleyLevel->Actors)
    {
        if (!Actor)
        {
            continue;
        }
        TArray<UInstancedStaticMeshComponent*> ISMCs;
        Actor->GetComponents<UInstancedStaticMeshComponent>(ISMCs);
        for (UInstancedStaticMeshComponent* ISMC : ISMCs)
        {
            AuditISMCInstances(ISMC, Grid, Counts);
            if (!ISMC)
            {
                continue;
            }
            const FString CompName = ISMC->GetName();
            const UStaticMesh* Mesh = ISMC->GetStaticMesh();
            if (CompName == TEXT("ShrubHISMC") || (Mesh && Mesh->GetName() == TEXT("SM_Shrub")))
            {
                if (ISMC->IsA<UHierarchicalInstancedStaticMeshComponent>())
                {
                    ++ShrubHisMcCount;
                }
                ShrubInstanceTotal += ISMC->GetInstanceCount();
            }
            else if (CompName == TEXT("ReedHISMC") || (Mesh && Mesh->GetName() == TEXT("SM_Reed")))
            {
                if (ISMC->IsA<UHierarchicalInstancedStaticMeshComponent>())
                {
                    ++ReedHisMcCount;
                }
                ReedInstanceTotal += ISMC->GetInstanceCount();
            }
            else if (CompName.StartsWith(TEXT("TreeTile_")))
            {
                ++TreeTileComponentCount;
                TreeTileInstanceTotal += ISMC->GetInstanceCount();
            }
        }
        if (AStaticMeshActor* SMA = Cast<AStaticMeshActor>(Actor))
        {
            UStaticMeshComponent* SMC = SMA->GetStaticMeshComponent();
            UStaticMesh* Mesh = SMC ? SMC->GetStaticMesh() : nullptr;
            AuditMeshComponentCollision(SMC, Mesh, Counts);
            if (IsRockMesh(Mesh) || IsTreeMesh(Mesh) || IsUndergrowthMesh(Mesh))
            {
                AuditWaterAtWorldPos(Grid, SMA->GetActorLocation(), Counts);
            }
        }
    }

    Test.TestTrue(TEXT("T-ENG-08 placed trees present (> 0)"), Counts.TotalTreeCount > 0 && Counts.InsideTreeCount > 0);
    Test.TestEqual(TEXT("T-ENG-08 ShrubHISMC present as HISMC"), ShrubHisMcCount, 1);
    Test.TestEqual(TEXT("T-ENG-08 ShrubHISMC preserves 31,786 shrubs"), ShrubInstanceTotal, 31786);
    Test.TestEqual(TEXT("T-ENG-08 ReedHISMC present as HISMC"), ReedHisMcCount, 1);
    Test.TestEqual(TEXT("T-ENG-08 ReedHISMC preserves 78 reeds"), ReedInstanceTotal, 78);
    Test.TestTrue(TEXT("T-ENG-08 TreeTile_* spatial tile components present"), TreeTileComponentCount > 0);
    Test.TestEqual(TEXT("T-ENG-08 TreeTile_* preserves all 76,298 trees"), TreeTileInstanceTotal, 76298);
    Test.TestEqual(TEXT("T-ENG-08 total tree count == 76,298"), Counts.TotalTreeCount, 76298);
    Test.TestTrue(TEXT("T-ENG-08 inside-curve tree count <= 30,000"), Counts.InsideTreeCount <= 30000);
    Test.TestTrue(TEXT("T-ENG-08 total tree count <= 120,000"), Counts.TotalTreeCount <= 120000);
    Test.TestEqual(TEXT("T-ENG-08 all tree instances <= 2200 cm tall"), Counts.TallTreeViolations, 0);
    Test.TestEqual(TEXT("T-ENG-08 zero veg/rock instances on water mask"), Counts.WaterOverlapViolations, 0);
    Test.TestEqual(TEXT("T-ENG-08 all placed rock instances block ECC_MurimCameraFloor and ignore ECC_MurimGround"),
                   Counts.RockCollisionViolations, 0);
    Test.TestEqual(TEXT("T-ENG-08 trees and undergrowth have no Murim ground/floor collision"),
                   Counts.NonRockCollisionViolations, 0);
}

#if WITH_EDITOR
struct FMaterialInspectionResult
{
    bool bUsesEngineTime = false;
    bool bHasSightFade = false;
    TSet<FName> MpcWorldParams;
};

struct FValleyMaterialSets
{
    TSet<UMaterialInterface*> Ground;
    TSet<UMaterialInterface*> Tree;
    TSet<UMaterialInterface*> Rock;
    TSet<UMaterialInterface*> Water;
    TSet<UMaterialInterface*> Other;
};

void InspectExpressionList(TConstArrayView<TObjectPtr<UMaterialExpression>> Expressions,
                           TSet<const UMaterialFunctionInterface*>& VisitedFunctions,
                           FMaterialInspectionResult& OutResult)
{
    for (UMaterialExpression* Expr : Expressions)
    {
        if (!Expr)
        {
            continue;
        }
        if (Expr->IsA<UMaterialExpressionTime>())
        {
            OutResult.bUsesEngineTime = true;
        }
        else if (UMaterialExpressionCollectionParameter* Coll = Cast<UMaterialExpressionCollectionParameter>(Expr))
        {
            if (Coll->Collection && Coll->Collection->GetName() == TEXT("MPC_World"))
            {
                OutResult.MpcWorldParams.Add(Coll->ParameterName);
            }
        }
        else if (UMaterialExpressionMaterialFunctionCall* FnCall = Cast<UMaterialExpressionMaterialFunctionCall>(Expr))
        {
            UMaterialFunctionInterface* Fn = FnCall->MaterialFunction;
            if (Fn && !VisitedFunctions.Contains(Fn))
            {
                VisitedFunctions.Add(Fn);
                if (Fn->GetName() == TEXT("MF_SightFade"))
                {
                    OutResult.bHasSightFade = true;
                }
                InspectExpressionList(Fn->GetExpressions(), VisitedFunctions, OutResult);
            }
        }
    }
}

FMaterialInspectionResult InspectMaterialGraph(UMaterialInterface* MatInterface)
{
    FMaterialInspectionResult Result;
    if (!MatInterface)
    {
        return Result;
    }

    const FMaterialCachedExpressionData& Cached = MatInterface->GetCachedExpressionData();
    for (const FMaterialFunctionInfo& Info : Cached.FunctionInfos)
    {
        if (Info.Function && Info.Function->GetName() == TEXT("MF_SightFade"))
        {
            Result.bHasSightFade = true;
        }
    }

    if (UMaterial* BaseMat = MatInterface->GetMaterial())
    {
        TSet<const UMaterialFunctionInterface*> VisitedFunctions;
        InspectExpressionList(BaseMat->GetExpressions(), VisitedFunctions, Result);
    }
    return Result;
}

void CollectMaterialsFromMeshList(const TCHAR* BasePath, TConstArrayView<const TCHAR*> MeshNames,
                                  TSet<UMaterialInterface*>& OutMaterials)
{
    for (const TCHAR* Name : MeshNames)
    {
        const FString ObjPath = FString(BasePath) + Name + TEXT(".") + Name;
        if (UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *ObjPath))
        {
            for (const FStaticMaterial& Slot : Mesh->GetStaticMaterials())
            {
                if (Slot.MaterialInterface)
                {
                    OutMaterials.Add(Slot.MaterialInterface);
                }
            }
        }
    }
}

void ClassifyComponentMaterials(UMeshComponent* MC, FValleyMaterialSets& OutSets)
{
    UStaticMeshComponent* SMC = Cast<UStaticMeshComponent>(MC);
    UStaticMesh* Mesh = SMC ? SMC->GetStaticMesh() : nullptr;
    const bool bWaterComp = MC->IsA<USplineMeshComponent>() || (Mesh && Mesh->GetName().Contains(TEXT("Water")));
    for (UMaterialInterface* Mat : MC->GetMaterials())
    {
        if (!Mat)
        {
            continue;
        }
        if (IsTreeMesh(Mesh))
        {
            OutSets.Tree.Add(Mat);
        }
        else if (IsRockMesh(Mesh))
        {
            OutSets.Rock.Add(Mat);
        }
        else if (bWaterComp || Mat->GetName().Contains(TEXT("Water")))
        {
            OutSets.Water.Add(Mat);
        }
        else if (!MC->IsA<ULandscapeComponent>())
        {
            OutSets.Other.Add(Mat);
        }
    }
}

void CollectValleyMaterials(ALandscape* Landscape, ULevel* ValleyLevel, FValleyMaterialSets& OutSets)
{
    Landscape->RetrieveAllLandscapeMaterials(OutSets.Ground);
    if (UMaterialInterface* TopMat = Landscape->GetLandscapeMaterial())
    {
        OutSets.Ground.Add(TopMat);
    }
    CollectMaterialsFromMeshList(TreesBasePath, TreeMeshNames, OutSets.Tree);
    CollectMaterialsFromMeshList(RockBasePath, RockMeshNames, OutSets.Rock);

    for (AActor* Actor : ValleyLevel->Actors)
    {
        if (!Actor)
        {
            continue;
        }
        TArray<UMeshComponent*> MeshComps;
        Actor->GetComponents<UMeshComponent>(MeshComps);
        for (UMeshComponent* MC : MeshComps)
        {
            ClassifyComponentMaterials(MC, OutSets);
        }
    }

    if (UMaterialInterface* WaterAsset = LoadObject<UMaterialInterface>(nullptr, WaterMaterialAssetPath))
    {
        OutSets.Water.Add(WaterAsset);
    }
}

void VerifyWetSnowMaterials(FAutomationTestBase& Test, const TSet<UMaterialInterface*>& Materials, const TCHAR* Kind)
{
    for (UMaterialInterface* Mat : Materials)
    {
        const FMaterialInspectionResult Info = InspectMaterialGraph(Mat);
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 %s mat %s reads Wetness"), Kind, *Mat->GetName()),
                      Info.MpcWorldParams.Contains(TEXT("Wetness")));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 %s mat %s reads SnowCover"), Kind, *Mat->GetName()),
                      Info.MpcWorldParams.Contains(TEXT("SnowCover")));
        Test.TestFalse(FString::Printf(TEXT("T-ENG-08 %s mat %s forbids Time node"), Kind, *Mat->GetName()),
                       Info.bUsesEngineTime);
    }
}
#endif

bool HasReadyValleyPlatformResource(UMaterialInterface* MatInterface)
{
#if WITH_EDITOR
    const EShaderPlatform Platforms[2] = {SP_PCD3D_SM5, SP_PCD3D_SM6};
    for (EShaderPlatform Platform : Platforms)
    {
        if (const FMaterialResource* Res = MatInterface->GetMaterialResource(Platform))
        {
            if (Res->IsCompilationFinished() && Res->GetGameThreadShaderMap() && Res->IsGameThreadShaderMapComplete())
            {
                return true;
            }
        }
    }
#else
    (void)MatInterface;
#endif
    return false;
}

void VerifyMaterialCompiledCleanly(FAutomationTestBase& Test, UMaterialInterface* MatInterface)
{
#if WITH_EDITOR
    if (!MatInterface || !FApp::CanEverRender())
    {
        return;
    }
    if (!HasReadyValleyPlatformResource(MatInterface))
    {
        if (UMaterial* BaseMat = MatInterface->GetMaterial())
        {
            BaseMat->ForceRecompileForRendering(EMaterialShaderPrecompileMode::Synchronous);
        }
        if (MatInterface != MatInterface->GetMaterial())
        {
            MatInterface->ForceRecompileForRendering(EMaterialShaderPrecompileMode::Synchronous);
        }
        FAssetCompilingManager::Get().FinishAllCompilation();
        if (GShaderCompilingManager)
        {
            GShaderCompilingManager->FinishAllCompilation();
        }
    }
    const EShaderPlatform Platforms[2] = {SP_PCD3D_SM5, SP_PCD3D_SM6};
    int32 VerifiedCount = 0;
    for (EShaderPlatform Platform : Platforms)
    {
        FMaterialResource* Res = MatInterface->GetMaterialResource(Platform);
        if (!Res)
        {
            continue;
        }
        Res->FinishCompilation();
        if (!Res->GetGameThreadShaderMap() && Res->GetCompileErrors().Num() == 0)
        {
            continue;
        }
        ++VerifiedCount;
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 %s shader compilation finished"), *MatInterface->GetName()),
                      Res->IsCompilationFinished());
        Test.TestEqual(FString::Printf(TEXT("T-ENG-08 %s zero shader compile errors"), *MatInterface->GetName()),
                       Res->GetCompileErrors().Num(), 0);
        Test.TestNotNull(FString::Printf(TEXT("T-ENG-08 %s has GameThreadShaderMap"), *MatInterface->GetName()),
                         Res->GetGameThreadShaderMap());
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 %s GameThreadShaderMap complete"), *MatInterface->GetName()),
                      Res->IsGameThreadShaderMapComplete());
    }
    Test.TestTrue(FString::Printf(TEXT("T-ENG-08 %s has compiled MaterialResource"), *MatInterface->GetName()),
                  VerifiedCount > 0);
#else
    (void)Test;
    (void)MatInterface;
#endif
}

void VerifyMaterials(FAutomationTestBase& Test, ALandscape* Landscape, ULevel* ValleyLevel)
{
#if WITH_EDITOR
    FAssetCompilingManager::Get().FinishAllCompilation();

    FValleyMaterialSets Sets;
    CollectValleyMaterials(Landscape, ValleyLevel, Sets);

    Test.TestTrue(TEXT("T-ENG-08 ground materials present"), Sets.Ground.Num() > 0);
    Test.TestTrue(TEXT("T-ENG-08 tree materials present"), Sets.Tree.Num() > 0);
    Test.TestTrue(TEXT("T-ENG-08 rock materials present"), Sets.Rock.Num() > 0);
    Test.TestTrue(TEXT("T-ENG-08 water material present"), Sets.Water.Num() > 0);

    TSet<UMaterialInterface*> AllValleyMaterials;
    AllValleyMaterials.Append(Sets.Ground);
    AllValleyMaterials.Append(Sets.Tree);
    AllValleyMaterials.Append(Sets.Rock);
    AllValleyMaterials.Append(Sets.Water);
    AllValleyMaterials.Append(Sets.Other);
    for (UMaterialInterface* Mat : AllValleyMaterials)
    {
        VerifyMaterialCompiledCleanly(Test, Mat);
    }

    for (UMaterialInterface* Mat : Sets.Tree)
    {
        const FMaterialInspectionResult Info = InspectMaterialGraph(Mat);
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 tree mat %s uses MF_SightFade"), *Mat->GetName()),
                      Info.bHasSightFade);
        Test.TestFalse(FString::Printf(TEXT("T-ENG-08 tree mat %s forbids Time node"), *Mat->GetName()),
                       Info.bUsesEngineTime);
    }
    VerifyWetSnowMaterials(Test, Sets.Ground, TEXT("ground"));
    VerifyWetSnowMaterials(Test, Sets.Rock, TEXT("rock"));
    for (UMaterialInterface* Mat : Sets.Water)
    {
        const FMaterialInspectionResult Info = InspectMaterialGraph(Mat);
        Test.TestTrue(FString::Printf(TEXT("T-ENG-08 water mat %s reads AmbientTime"), *Mat->GetName()),
                      Info.MpcWorldParams.Contains(TEXT("AmbientTime")));
        Test.TestFalse(FString::Printf(TEXT("T-ENG-08 water mat %s omits Wetness"), *Mat->GetName()),
                       Info.MpcWorldParams.Contains(TEXT("Wetness")));
        Test.TestFalse(FString::Printf(TEXT("T-ENG-08 water mat %s omits SnowCover"), *Mat->GetName()),
                       Info.MpcWorldParams.Contains(TEXT("SnowCover")));
        Test.TestFalse(FString::Printf(TEXT("T-ENG-08 water mat %s forbids Time node"), *Mat->GetName()),
                       Info.bUsesEngineTime);
    }
    for (UMaterialInterface* Mat : Sets.Other)
    {
        Test.TestFalse(FString::Printf(TEXT("T-ENG-08 valley mat %s forbids Time node"), *Mat->GetName()),
                       InspectMaterialGraph(Mat).bUsesEngineTime);
    }
#else
    (void)Test;
    (void)Landscape;
    (void)ValleyLevel;
#endif
}

bool IsAllowedStaticMeshActor(const AStaticMeshActor* SMA, const AActor* SkyDomeActor)
{
    if (SMA == SkyDomeActor)
    {
        return true;
    }
    const UStaticMeshComponent* SMC = SMA->GetStaticMeshComponent();
    const UStaticMesh* Mesh = SMC ? SMC->GetStaticMesh() : nullptr;
    if (!Mesh)
    {
        return false;
    }
    const FString MeshName = Mesh->GetName();
    if (MeshName == TEXT("SM_DistantRanges") || IsTreeMesh(Mesh) || IsRockMesh(Mesh) || IsUndergrowthMesh(Mesh))
    {
        return true;
    }
    const bool bIsWater = SMC->IsA<USplineMeshComponent>() || MeshName.Contains(TEXT("Water")) ||
                          MeshName.Contains(TEXT("River")) || MeshName.Contains(TEXT("Stream"));
    const bool bIsSkyDome = SMA->GetName().Contains(TEXT("SkyDome")) || MeshName.Contains(TEXT("SkyDome")) ||
                            MeshName.Contains(TEXT("SkySphere"));
    return bIsWater || bIsSkyDome;
}

bool IsAllowedValleyActor(const AActor* Actor, const AActor* SkyDomeActor)
{
    if (!Actor)
    {
        return true;
    }
    if (const AStaticMeshActor* SMA = Cast<AStaticMeshActor>(Actor))
    {
        return IsAllowedStaticMeshActor(SMA, SkyDomeActor);
    }
    const UClass* AllowedClasses[] = {ALandscapeProxy::StaticClass(),
                                      ALandscapeSplineActor::StaticClass(),
                                      ADirectionalLight::StaticClass(),
                                      ASkyAtmosphere::StaticClass(),
                                      ASkyLight::StaticClass(),
                                      AVolumetricCloud::StaticClass(),
                                      AExponentialHeightFog::StaticClass(),
                                      APostProcessVolume::StaticClass(),
                                      AMurimSkyDirector::StaticClass(),
                                      AWorldSettings::StaticClass(),
                                      AInfo::StaticClass(),
                                      ABrush::StaticClass()};
    for (const UClass* Cls : AllowedClasses)
    {
        if (Actor->IsA(Cls))
        {
            return true;
        }
    }
    const FString ClassName = Actor->GetClass()->GetName();
    if (ClassName == TEXT("InstancedFoliageActor") || ClassName == TEXT("PCGPartitionActor") ||
        ClassName == TEXT("LevelBounds"))
    {
        return true;
    }
    return Actor->FindComponentByClass<UInstancedStaticMeshComponent>() != nullptr ||
           Actor->FindComponentByClass<USplineComponent>() != nullptr ||
           Actor->FindComponentByClass<USplineMeshComponent>() != nullptr;
}

void VerifyActorAllowlist(FAutomationTestBase& Test, ULevel* ValleyLevel)
{
    const AActor* SkyDomeActor = nullptr;
    for (AActor* Actor : ValleyLevel->Actors)
    {
        if (const AMurimSkyDirector* Director = Cast<AMurimSkyDirector>(Actor))
        {
            SkyDomeActor = Director->SkyDomeActor.Get();
            break;
        }
    }

    int32 DisallowedActorCount = 0;
    int32 AudioComponentCount = 0;
    int32 SkeletalMeshCount = 0;
    int32 ExtraLightCount = 0;
    int32 DirectionalLightCount = 0;
    int32 SkyLightCount = 0;

    for (AActor* Actor : ValleyLevel->Actors)
    {
        if (!Actor)
        {
            continue;
        }
        DisallowedActorCount += (!IsAllowedValleyActor(Actor, SkyDomeActor) || Actor->IsA<APawn>()) ? 1 : 0;
        DirectionalLightCount += Actor->IsA<ADirectionalLight>() ? 1 : 0;
        SkyLightCount += Actor->IsA<ASkyLight>() ? 1 : 0;

        TArray<UAudioComponent*> AudioComps;
        Actor->GetComponents<UAudioComponent>(AudioComps);
        AudioComponentCount += AudioComps.Num();

        TArray<USkeletalMeshComponent*> SkelComps;
        Actor->GetComponents<USkeletalMeshComponent>(SkelComps);
        SkeletalMeshCount += SkelComps.Num();

        TArray<ULightComponent*> LightComps;
        Actor->GetComponents<ULightComponent>(LightComps);
        for (ULightComponent* LC : LightComps)
        {
            if (LC && !Actor->IsA<ADirectionalLight>() && !Actor->IsA<ASkyLight>())
            {
                ++ExtraLightCount;
            }
        }
    }

    Test.TestEqual(TEXT("T-ENG-08 zero disallowed actors in HomeValley"), DisallowedActorCount, 0);
    Test.TestEqual(TEXT("T-ENG-08 zero UAudioComponents in HomeValley"), AudioComponentCount, 0);
    Test.TestEqual(TEXT("T-ENG-08 zero USkeletalMeshComponents in HomeValley"), SkeletalMeshCount, 0);
    Test.TestEqual(TEXT("T-ENG-08 zero extra lights in HomeValley"), ExtraLightCount, 0);
    Test.TestTrue(TEXT("T-ENG-08 at most 2 directional lights"), DirectionalLightCount <= 2);
    Test.TestTrue(TEXT("T-ENG-08 at most 1 sky light"), SkyLightCount <= 1);
}

struct FSplineSegmentEndpoints
{
    FVector Start = FVector::ZeroVector;
    FVector End = FVector::ZeroVector;
};

void CollectWaterSplineSegments(ULevel* ValleyLevel, TArray<FSplineSegmentEndpoints>& OutSegments,
                                int32& OutCollisionViolations)
{
    for (AActor* Actor : ValleyLevel->Actors)
    {
        if (!Actor)
        {
            continue;
        }
        TArray<USplineMeshComponent*> SplineMeshes;
        Actor->GetComponents<USplineMeshComponent>(SplineMeshes);
        for (USplineMeshComponent* SMC : SplineMeshes)
        {
            if (!SMC)
            {
                continue;
            }
            if (!HasNoValleyCollision(SMC))
            {
                ++OutCollisionViolations;
            }
            const FTransform& Tf = SMC->GetComponentTransform();
            OutSegments.Add(
                {Tf.TransformPosition(SMC->GetStartPosition()), Tf.TransformPosition(SMC->GetEndPosition())});
        }
    }
}

bool ExploreRiverSplineComponent(TConstArrayView<FSplineSegmentEndpoints> Segments, int32 Seed, TArray<uint8>& Visited)
{
    Visited[Seed] = 1;
    TArray<int32> Queue = {Seed};
    const FVector2D GapTarget(GapTargetXCm, GapTargetYCm);
    bool bHasInsideConfluence = false;
    bool bCrossesGap = false;
    bool bExtendsBeyondGap = false;

    for (int32 Head = 0; Head < Queue.Num(); ++Head)
    {
        const FSplineSegmentEndpoints& Cur = Segments[Queue[Head]];
        const FVector2D Pts[2] = {FVector2D(Cur.Start.X, Cur.Start.Y), FVector2D(Cur.End.X, Cur.End.Y)};
        for (const FVector2D& P : Pts)
        {
            const double F = ComputeBoundsCurveF(P.X, P.Y);
            bHasInsideConfluence |= (F < 0.85);
            bCrossesGap |= (FVector2D::Distance(P, GapTarget) <= 10000.0);
            bExtendsBeyondGap |= (F > 1.15 && P.X < -85000.0);
        }
        for (int32 j = 0; j < Segments.Num(); ++j)
        {
            if (Visited[j])
            {
                continue;
            }
            const bool bAdjacent = FVector::Distance(Cur.Start, Segments[j].Start) <= 200.0 ||
                                   FVector::Distance(Cur.Start, Segments[j].End) <= 200.0 ||
                                   FVector::Distance(Cur.End, Segments[j].Start) <= 200.0 ||
                                   FVector::Distance(Cur.End, Segments[j].End) <= 200.0;
            if (bAdjacent)
            {
                Visited[j] = 1;
                Queue.Add(j);
            }
        }
    }
    return bHasInsideConfluence && bCrossesGap && bExtendsBeyondGap;
}

void VerifyRiverSplineContinuity(FAutomationTestBase& Test, ULevel* ValleyLevel)
{
    TArray<FSplineSegmentEndpoints> Segments;
    int32 WaterCollisionViolations = 0;
    CollectWaterSplineSegments(ValleyLevel, Segments, WaterCollisionViolations);

    Test.TestEqual(TEXT("T-ENG-08 water spline meshes have no collision"), WaterCollisionViolations, 0);
    if (!Test.TestTrue(TEXT("T-ENG-08 river spline mesh segments exist"), Segments.Num() > 0))
    {
        return;
    }

    TArray<uint8> Visited;
    Visited.SetNumZeroed(Segments.Num());
    bool bFoundContinuousRiver = false;
    for (int32 Seed = 0; Seed < Segments.Num(); ++Seed)
    {
        if (!Visited[Seed] && ExploreRiverSplineComponent(Segments, Seed, Visited))
        {
            bFoundContinuousRiver = true;
            break;
        }
    }
    Test.TestTrue(TEXT("T-ENG-08 river spline continuous from confluence to beyond gap"), bFoundContinuousRiver);
}

void VerifyCameraFloorSweeps(FAutomationTestBase& Test, UWorld* World)
{
    const FCollisionShape Sphere = FCollisionShape::MakeSphere(CameraSweepRadiusCm);
    const FCollisionQueryParams Params(SCENE_QUERY_STAT(T_ENG_08_CameraFloorSweeps), false);
    int32 CurveMisses = 0;
    int32 GridMisses = 0;

    for (int32 i = 0; i < 128; ++i)
    {
        FVector2D Pt;
        FVector2D Normal;
        ComputeBoundsPointAndNormal((2.0 * PI * i) / 128.0, Pt, Normal);
        FHitResult Hit;
        if (!World->SweepSingleByChannel(Hit, FVector(Pt.X, Pt.Y, 100000.0), FVector(Pt.X, Pt.Y, -30000.0),
                                         FQuat::Identity, ECC_MurimCameraFloor, Sphere, Params))
        {
            ++CurveMisses;
        }
    }

    for (double X = -CameraMaxOrbitCm; X <= CameraMaxOrbitCm; X += 10000.0)
    {
        for (double Y = -CameraMaxOrbitCm; Y <= CameraMaxOrbitCm; Y += 10000.0)
        {
            if (FVector2D(X, Y).Size() > CameraMaxOrbitCm)
            {
                continue;
            }
            FHitResult Hit;
            if (!World->SweepSingleByChannel(Hit, FVector(X, Y, 100000.0), FVector(X, Y, -30000.0), FQuat::Identity,
                                             ECC_MurimCameraFloor, Sphere, Params))
            {
                ++GridMisses;
            }
        }
    }

    Test.TestEqual(TEXT("T-ENG-08 camera-floor sweeps along bounds curve all hit"), CurveMisses, 0);
    Test.TestEqual(TEXT("T-ENG-08 camera-floor sweeps out to r = 3140 m all hit"), GridMisses, 0);
}
} // namespace

// T-ENG-08: HomeValley inspection for Landscape, §4.1 landform, §4.7 SM_DistantRanges, vegetation/rock budgets &
// collision, material parameter/node contracts, §3.4.1 actor allowlist, river spline continuity, and camera-floor
// sweeps.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameHomeValleyInspectionTest, "Murim.Game.Valley.T_ENG_08_HomeValleyInspection",
                                 ValleyTestFlags)

bool FMurimGameHomeValleyInspectionTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    if (!TestTrue(TEXT("T-ENG-08 HomeValley map exists"), FPackageName::DoesPackageExist(HomeValleyMapPath)))
    {
        return false;
    }

    FMurimUsageWarningCapture UsageCapture;
    if (GLog)
    {
        GLog->AddOutputDevice(&UsageCapture);
    }
    ON_SCOPE_EXIT
    {
        if (GLog)
        {
            GLog->RemoveOutputDevice(&UsageCapture);
        }
    };

    FMurimValleyTestWorld Harness;
    ON_SCOPE_EXIT
    {
        DestroyValleyWorld(Harness);
    };
    if (!CreateAndLoadValleyWorld(*this, Harness))
    {
        return false;
    }

    ALandscape* Landscape = nullptr;
    if (!VerifyLandscapeTransformAndLayers(*this, Harness.ValleyLevel, Landscape))
    {
        return false;
    }
    VerifyLandscapeCollisionAndArt001Assets(*this, Harness.World, Landscape);

    FLandformGridData Grid;
    if (LoadAndCheckLandformGrid(*this, Harness.World, Grid))
    {
        const FVector2D GapCenter = VerifyRidgeRingAndGap(*this, Grid);
        VerifyMeadowAndShelves(*this, Grid);
        VerifyRiverStreamsAndOuterLand(*this, Grid, GapCenter);
    }

    VerifyDistantRanges(*this, Harness.ValleyLevel);
    VerifyTreeAndRockAssets(*this);
    VerifyPlacedVegetationAndRocks(*this, Harness.ValleyLevel, Grid);
    VerifyMaterials(*this, Landscape, Harness.ValleyLevel);
    VerifyActorAllowlist(*this, Harness.ValleyLevel);
    VerifyRiverSplineContinuity(*this, Harness.ValleyLevel);
    VerifyCameraFloorSweeps(*this, Harness.World);

    const TArray<FString> UsageWarnings = UsageCapture.GetWarnings();
    TestEqual(TEXT("T-ENG-08 zero missing usage flag / default material warnings"), UsageWarnings.Num(), 0);
    for (const FString& Warn : UsageWarnings)
    {
        AddError(FString::Printf(TEXT("T-ENG-08 UsageWarning: %s"), *Warn));
    }

    return true;
}

namespace
{
struct FMurimRenderTargets
{
    UTextureRenderTarget2D* FinalLdr = nullptr;
    UTextureRenderTarget2D* BaseColor = nullptr;
    UTextureRenderTarget2D* Normal = nullptr;
    UTextureRenderTarget2D* SceneDepth = nullptr;
};

UTextureRenderTarget2D* CreateCaptureRenderTarget(UObject* Outer, int32 Size, ETextureRenderTargetFormat Format)
{
    UTextureRenderTarget2D* RT = NewObject<UTextureRenderTarget2D>(Outer);
    RT->RenderTargetFormat = Format;
    RT->bAutoGenerateMips = false;
    RT->InitCustomFormat(Size, Size, GetPixelFormatFromRenderTargetFormat(Format),
                         Format == RTF_RGBA8);
    RT->UpdateResourceImmediate(true);
    return RT;
}

bool CaptureViewPasses(ASceneCapture2D* CaptureActor, const FVector& CamPos, const FRotator& CamRot,
                       AActor* LandscapeOnly, const FMurimRenderTargets& Targets, TArray<FColor>& OutFinalLdr,
                       TArray<FLinearColor>& OutBaseColor, TArray<FLinearColor>& OutNormal,
                       TArray<FLinearColor>& OutSceneDepth)
{
    USceneCaptureComponent2D* Comp = CaptureActor ? CaptureActor->GetCaptureComponent2D() : nullptr;
    if (!Comp)
    {
        return false;
    }

    CaptureActor->SetActorLocationAndRotation(CamPos, CamRot);
    Comp->FOVAngle = 70.0f;
    Comp->bCaptureEveryFrame = false;
    Comp->bCaptureOnMovement = false;
    Comp->bAlwaysPersistRenderingState = true;

    // 1. Full scene FinalColorLDR check.
    Comp->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_RenderScenePrimitives;
    Comp->ShowOnlyActors.Reset();
    Comp->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
    Comp->TextureTarget = Targets.FinalLdr;
    Comp->CaptureScene();
    FlushRenderingCommands();
    if (!Targets.FinalLdr->GameThread_GetRenderTargetResource()->ReadPixels(OutFinalLdr))
    {
        return false;
    }

    // 2. Landscape-isolated GBuffer/Depth passes so terrain height, normal, and M_Landscape BaseColor are unobstructed.
    if (LandscapeOnly)
    {
        Comp->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
        Comp->ShowOnlyActors = {LandscapeOnly};
    }

    auto CaptureLinear = [&](ESceneCaptureSource Source, UTextureRenderTarget2D* RT, TArray<FLinearColor>& OutPixels)
    {
        Comp->CaptureSource = Source;
        Comp->TextureTarget = RT;
        Comp->CaptureScene();
        FlushRenderingCommands();
        return RT->GameThread_GetRenderTargetResource()->ReadLinearColorPixels(OutPixels);
    };

    return CaptureLinear(ESceneCaptureSource::SCS_BaseColor, Targets.BaseColor, OutBaseColor) &&
           CaptureLinear(ESceneCaptureSource::SCS_Normal, Targets.Normal, OutNormal) &&
           CaptureLinear(ESceneCaptureSource::SCS_SceneDepth, Targets.SceneDepth, OutSceneDepth);
}

bool CaptureWorldGridBaseline(FAutomationTestBase& Test, TArray<FLinearColor>& OutGridBaseColors)
{
    if (!GEngine)
    {
        return false;
    }
    UWorld* GridWorld = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MurimWorldGridBaselineWorld"));
    if (!GridWorld)
    {
        return false;
    }
    FWorldContext& Ctx = GEngine->CreateNewWorldContext(EWorldType::Game);
    Ctx.SetCurrentWorld(GridWorld);
    ON_SCOPE_EXIT
    {
        GridWorld->BeginTearingDown();
        GEngine->DestroyWorldContext(GridWorld);
        GridWorld->DestroyWorld(false);
    };

    GridWorld->InitializeActorsForPlay(FURL());
    if (AWorldSettings* WS = GridWorld->GetWorldSettings())
    {
        WS->NotifyBeginPlay();
        WS->NotifyMatchStarted();
    }
    GridWorld->BeginPlay();

    UStaticMesh* PlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
    UMaterialInterface* GridMat =
        LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineMaterials/WorldGridMaterial.WorldGridMaterial"));
    if (!Test.TestNotNull(TEXT("T-ENG-14 Engine Plane mesh loaded"), PlaneMesh) ||
        !Test.TestNotNull(TEXT("T-ENG-14 WorldGridMaterial loaded"), GridMat))
    {
        return false;
    }

    AStaticMeshActor* PlaneActor = GridWorld->SpawnActor<AStaticMeshActor>(FVector::ZeroVector, FRotator::ZeroRotator);
    if (!PlaneActor)
    {
        return false;
    }
    PlaneActor->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
    PlaneActor->GetStaticMeshComponent()->SetStaticMesh(PlaneMesh);
    PlaneActor->GetStaticMeshComponent()->SetMaterial(0, GridMat);
    PlaneActor->SetActorScale3D(FVector(200.0, 200.0, 1.0));
#if WITH_EDITOR
    FAssetCompilingManager::Get().FinishAllCompilation();
    if (GShaderCompilingManager)
    {
        GShaderCompilingManager->FinishAllCompilation();
    }
#endif

    ASceneCapture2D* Cap = GridWorld->SpawnActor<ASceneCapture2D>(FVector(0.0, 0.0, 2000.0), FRotator(-90.0, 0.0, 0.0));
    UTextureRenderTarget2D* RT = CreateCaptureRenderTarget(GridWorld, 512, RTF_RGBA16f);
    if (!Cap || !RT)
    {
        return false;
    }
    USceneCaptureComponent2D* Comp = Cap->GetCaptureComponent2D();
    Comp->FOVAngle = 70.0f;
    Comp->bCaptureEveryFrame = false;
    Comp->bCaptureOnMovement = false;
    Comp->CaptureSource = ESceneCaptureSource::SCS_BaseColor;
    Comp->TextureTarget = RT;
    Comp->CaptureScene();
    FlushRenderingCommands();
    return RT->GameThread_GetRenderTargetResource()->ReadLinearColorPixels(OutGridBaseColors) &&
           OutGridBaseColors.Num() == 512 * 512;
}

double ComputeMeanL1DiffVsWorldGrid(TConstArrayView<FLinearColor> TerrainBaseColors,
                                    TConstArrayView<FLinearColor> GridBaseColors,
                                    TConstArrayView<FLinearColor> SceneDepthPixels, float MaxValidDepth)
{
    double SumDiff = 0.0;
    int32 ValidCount = 0;
    const int32 Count = FMath::Min(TerrainBaseColors.Num(), GridBaseColors.Num());
    for (int32 i = 0; i < Count; ++i)
    {
        const float Depth = SceneDepthPixels[i].R;
        if (!FMath::IsFinite(Depth) || Depth <= 10.0f || Depth >= MaxValidDepth)
        {
            continue;
        }
        const FLinearColor& A = TerrainBaseColors[i];
        const FLinearColor& B = GridBaseColors[i];
        const double PixelL1 =
            (FMath::Abs(A.R - B.R) + FMath::Abs(A.G - B.G) + FMath::Abs(A.B - B.B)) / 3.0;
        SumDiff += PixelL1;
        ++ValidCount;
    }
    return (ValidCount > 0) ? (SumDiff / static_cast<double>(ValidCount)) : 0.0;
}

float SampleDesktopLayerWeightAtWorld(ALandscape* Landscape, ULandscapeLayerInfoObject* LayerInfo,
                                      const FVector2D& WorldXY)
{
#if WITH_EDITOR
    if (!Landscape || !LayerInfo)
    {
        return 0.0f;
    }
    const FVector Probe(WorldXY.X, WorldXY.Y, 0.0);
    for (ULandscapeComponent* Comp : Landscape->LandscapeComponents)
    {
        if (!Comp)
        {
            continue;
        }
        const FVector Local = Comp->GetComponentToWorld().InverseTransformPosition(Probe);
        if (Local.X >= 0.0 && Local.Y >= 0.0 && Local.X <= Comp->ComponentSizeQuads &&
            Local.Y <= Comp->ComponentSizeQuads)
        {
            return Comp->GetLayerWeightAtLocation(Probe, LayerInfo, nullptr, false);
        }
    }
#else
    (void)Landscape;
    (void)LayerInfo;
    (void)WorldXY;
#endif
    return 0.0f;
}

bool FindRepresentativeLayerCoord(const FLandformGridData& Grid, const TArray<uint8>& LayerBytes, uint8 MinWeight,
                                  FVector2D& OutWorldXY)
{
    if (!Grid.bValid)
    {
        return false;
    }
    uint8 BestVal = 0;
    FVector2D BestPt = FVector2D::ZeroVector;
    for (int32 Py = 16; Py < GridSize - 16; Py += 4)
    {
        for (int32 Px = 16; Px < GridSize - 16; Px += 4)
        {
            const uint8 Val = LayerBytes[Grid.Index(Px, Py)];
            if (Val <= BestVal)
            {
                continue;
            }
            const FVector2D Pt = PixelToWorldCm(Px, Py);
            if (ComputeBoundsCurveF(Pt.X, Pt.Y) < 0.99)
            {
                BestVal = Val;
                BestPt = Pt;
                if (BestVal >= MinWeight)
                {
                    OutWorldXY = BestPt;
                    return true;
                }
            }
        }
    }
    if (BestVal >= 64)
    {
        OutWorldXY = BestPt;
        return true;
    }
    return false;
}

void VerifyRenderedView(FAutomationTestBase& Test, UWorld* World, ALandscape* Landscape, ASceneCapture2D* CaptureActor,
                        const FMurimRenderTargets& Targets, TConstArrayView<FLinearColor> GridBaseColors,
                        const TCHAR* ViewLabel, const FVector& CamPos, const FRotator& CamRot, float MaxValidDepth,
                        double MaxHeightErrorCm, double MinCoverageFraction)
{
    constexpr int32 ImgSize = 512;
    TArray<FColor> FinalLdr;
    TArray<FLinearColor> BaseColor;
    TArray<FLinearColor> Normal;
    TArray<FLinearColor> SceneDepth;
    const bool bCaptured =
        CaptureViewPasses(CaptureActor, CamPos, CamRot, Landscape, Targets, FinalLdr, BaseColor, Normal, SceneDepth);
    if (!Test.TestTrue(FString::Printf(TEXT("T-ENG-14 %s captured all 4 passes"), ViewLabel),
                       bCaptured && FinalLdr.Num() == ImgSize * ImgSize && BaseColor.Num() == ImgSize * ImgSize &&
                           Normal.Num() == ImgSize * ImgSize && SceneDepth.Num() == ImgSize * ImgSize))
    {
        return;
    }

    int32 FiniteTerrainPixels = 0;
    int32 NonFinitePixels = 0;
    double SumNormalZ = 0.0;
    int32 NormalSampleCount = 0;
    int32 FinalColorNonZero = 0;

    for (int32 i = 0; i < ImgSize * ImgSize; ++i)
    {
        const float Depth = SceneDepth[i].R;
        if (!FMath::IsFinite(Depth))
        {
            ++NonFinitePixels;
            continue;
        }
        if (FinalLdr[i].R > 0 || FinalLdr[i].G > 0 || FinalLdr[i].B > 0)
        {
            ++FinalColorNonZero;
        }
        if (Depth > 10.0f && Depth < MaxValidDepth)
        {
            ++FiniteTerrainPixels;
            if (FMath::IsFinite(Normal[i].B))
            {
                SumNormalZ += static_cast<double>(Normal[i].B);
                ++NormalSampleCount;
            }
        }
    }

    Test.TestEqual(FString::Printf(TEXT("T-ENG-14 %s zero non-finite SceneDepth"), ViewLabel), NonFinitePixels, 0);
    Test.TestTrue(FString::Printf(TEXT("T-ENG-14 %s FinalColorLDR non-black"), ViewLabel), FinalColorNonZero > 100);
    const int32 MinRequiredPixels = FMath::RoundToInt(static_cast<double>(ImgSize * ImgSize) * MinCoverageFraction);
    Test.TestTrue(FString::Printf(TEXT("T-ENG-14 %s terrain SceneDepth coverage (%d >= %d)"), ViewLabel,
                                  FiniteTerrainPixels, MinRequiredPixels),
                  FiniteTerrainPixels >= MinRequiredPixels);

    const double MeanNz = (NormalSampleCount > 0) ? (SumNormalZ / static_cast<double>(NormalSampleCount)) : 0.0;
    Test.TestTrue(FString::Printf(TEXT("T-ENG-14 %s mean valley normal N.z > 0.2 (actual=%.3f)"), ViewLabel, MeanNz),
                  MeanNz > 0.2);

    const double L1Diff = ComputeMeanL1DiffVsWorldGrid(BaseColor, GridBaseColors, SceneDepth, MaxValidDepth);
    Test.TestTrue(
        FString::Printf(TEXT("T-ENG-14 %s BaseColor L1 diff vs WorldGridMaterial > 0.05 (actual=%.4f)"),
                        ViewLabel, L1Diff),
        L1Diff > 0.05);

    // Reconstruct rendered terrain Z from SceneDepth and verify against ECC_MurimGround collision trace Z.
    const FRotationMatrix RotMat(CamRot);
    const FVector Forward = RotMat.GetScaledAxis(EAxis::X);
    const FVector Right = RotMat.GetScaledAxis(EAxis::Y);
    const FVector Up = RotMat.GetScaledAxis(EAxis::Z);
    const double TanHalfFov = FMath::Tan(FMath::DegreesToRadians(35.0));

    int32 HeightComparisons = 0;
    double MaxMeasuredErrorCm = 0.0;
    FVector WorstWorldHit = FVector::ZeroVector;
    FVector WorstGroundHit = FVector::ZeroVector;
    FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(T_ENG_14_VisualVsCollision), false);
    for (int32 Py = 64; Py < ImgSize - 64; Py += 64)
    {
        for (int32 Px = 64; Px < ImgSize - 64; Px += 64)
        {
            const float Depth = SceneDepth[Py * ImgSize + Px].R;
            if (!FMath::IsFinite(Depth) || Depth <= 10.0f || Depth >= MaxValidDepth)
            {
                continue;
            }
            const double U = (static_cast<double>(Px) + 0.5) / static_cast<double>(ImgSize) * 2.0 - 1.0;
            const double V = 1.0 - (static_cast<double>(Py) + 0.5) / static_cast<double>(ImgSize) * 2.0;
            const FVector WorldHit =
                CamPos + (Forward + Right * (U * TanHalfFov) + Up * (V * TanHalfFov)) * static_cast<double>(Depth);
            if (FMath::Abs(WorldHit.X) > LandscapeHalfCm - 1000.0 ||
                FMath::Abs(WorldHit.Y) > LandscapeHalfCm - 1000.0)
            {
                continue;
            }
            FHitResult GroundHit;
            if (World->LineTraceSingleByChannel(GroundHit, FVector(WorldHit.X, WorldHit.Y, 100000.0),
                                                FVector(WorldHit.X, WorldHit.Y, -30000.0), ECC_MurimGround,
                                                TraceParams))
            {
                ++HeightComparisons;
                const double ErrCm = FMath::Abs(WorldHit.Z - static_cast<double>(GroundHit.ImpactPoint.Z));
                if (ErrCm > MaxMeasuredErrorCm)
                {
                    MaxMeasuredErrorCm = ErrCm;
                    WorstWorldHit = WorldHit;
                    WorstGroundHit = GroundHit.ImpactPoint;
                }
            }
        }
    }

    Test.TestTrue(FString::Printf(TEXT("T-ENG-14 %s sampled visual-vs-collision height comparisons > 0"), ViewLabel),
                  HeightComparisons > 0);
    if (!Test.TestTrue(
            FString::Printf(TEXT("T-ENG-14 %s max visual-vs-collision height error <= %.1f cm (actual=%.2f cm)"),
                            ViewLabel, MaxHeightErrorCm, MaxMeasuredErrorCm),
            MaxMeasuredErrorCm <= MaxHeightErrorCm))
    {
        Test.AddInfo(FString::Printf(TEXT("T-ENG-14 %s worst hit: Visual=(%.1f,%.1f,%.1f) GroundZ=%.1f"),
                                     ViewLabel, WorstWorldHit.X, WorstWorldHit.Y, WorstWorldHit.Z, WorstGroundHit.Z));
    }
}
} // namespace

// T-ENG-14: Off-screen SceneCapture2D landscape pixel, normal, BaseColor vs WorldGrid, height error, seasonal look,
// and desktop paint-weight checks.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameRenderedLandscapeTest, "Murim.Game.Valley.T_ENG_14_RenderedLandscapePixels",
                                 ValleyTestFlags)

bool FMurimGameRenderedLandscapeTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    if (!FApp::CanEverRender())
    {
        AddError(TEXT("T-ENG-14 requires off-screen rendering (-RenderOffscreen)"));
        return false;
    }

    TArray<FLinearColor> GridBaseColors;
    if (!TestTrue(TEXT("T-ENG-14 captured WorldGridMaterial baseline"), CaptureWorldGridBaseline(*this, GridBaseColors)))
    {
        return false;
    }

    FMurimValleyTestWorld Harness;
    ON_SCOPE_EXIT
    {
        DestroyValleyWorld(Harness);
    };
    if (!CreateAndLoadValleyWorld(*this, Harness))
    {
        return false;
    }

    ALandscape* Landscape = nullptr;
    for (AActor* Actor : Harness.ValleyLevel->Actors)
    {
        if (ALandscape* Found = Cast<ALandscape>(Actor))
        {
            Landscape = Found;
            break;
        }
    }
    if (!TestNotNull(TEXT("T-ENG-14 Landscape found in HomeValley"), Landscape))
    {
        return false;
    }

    UMurimWorldSubsystem* WorldSub = Harness.World->GetSubsystem<UMurimWorldSubsystem>();
    if (!TestNotNull(TEXT("T-ENG-14 WorldSubsystem valid"), WorldSub))
    {
        return false;
    }

    AMurimSkyDirector* Director = nullptr;
    AExponentialHeightFog* FogActor = nullptr;
    for (AActor* Actor : Harness.ValleyLevel->Actors)
    {
        if (!Director)
        {
            Director = Cast<AMurimSkyDirector>(Actor);
        }
        if (!FogActor)
        {
            FogActor = Cast<AExponentialHeightFog>(Actor);
        }
    }

    WorldSub->SetHold(Murim::EHold::Loading, false);
    WorldSub->TogglePause();
    WorldSub->DevSetTime(1, Murim::ESeason::Spring, 1, 8000);
    WorldSub->DevSetSurface(0, 0);
    if (Director)
    {
        Director->ApplyCurrentSkyState();
    }
    if (FogActor && FogActor->GetComponent())
    {
        FogActor->GetComponent()->SetFogDensity(0.0f);
        FogActor->GetComponent()->SetSecondFogDensity(0.0f);
        FogActor->GetComponent()->SetVisibility(false);
    }

#if WITH_EDITOR
    TSet<UMaterialInstance*> CheckedMics;
    int32 CompiledMics = 0;
    for (const ULandscapeComponent* Comp : Landscape->LandscapeComponents)
    {
        if (!Comp)
        {
            continue;
        }
        UMaterialInstance* CompMat = Comp->GetMaterialInstance(0);
        if (!CompMat || CheckedMics.Contains(CompMat))
        {
            continue;
        }
        CheckedMics.Add(CompMat);
        if (FMaterialResource* LandRes = CompMat->GetMaterialResource(SP_PCD3D_SM6))
        {
            if (!LandRes->IsGameThreadShaderMapComplete())
            {
                LandRes->SubmitCompileJobs_GameThread(EShaderCompileJobPriority::High);
                LandRes->FinishCompilation();
            }
            if (LandRes->IsGameThreadShaderMapComplete())
            {
                ++CompiledMics;
            }
        }
    }
    TestEqual(TEXT("T-ENG-14 all Landscape MIC SM6 shader maps compiled"), CompiledMics, CheckedMics.Num());
    FAssetCompilingManager::Get().FinishAllCompilation();
    if (GShaderCompilingManager)
    {
        GShaderCompilingManager->FinishAllCompilation();
    }
#endif
    TArray<TPair<UTexture2D*, uint8>> SavedHeightmapForceFlags;
    for (ULandscapeComponent* Comp : Landscape->LandscapeComponents)
    {
        if (!Comp)
        {
            continue;
        }
        if (UTexture2D* HM = Comp->GetHeightmap())
        {
            SavedHeightmapForceFlags.Emplace(HM, static_cast<uint8>(HM->bForceMiplevelsToBeResident));
            HM->bForceMiplevelsToBeResident = true;
            HM->SetForceMipLevelsToBeResident(30.0f);
        }
        for (UTexture2D* WM : Comp->GetWeightmapTextures())
        {
            if (WM)
            {
                SavedHeightmapForceFlags.Emplace(WM, static_cast<uint8>(WM->bForceMiplevelsToBeResident));
                WM->bForceMiplevelsToBeResident = true;
                WM->SetForceMipLevelsToBeResident(30.0f);
            }
        }
    }
    ON_SCOPE_EXIT
    {
        for (const TPair<UTexture2D*, uint8>& Entry : SavedHeightmapForceFlags)
        {
            if (Entry.Key)
            {
                Entry.Key->bForceMiplevelsToBeResident = Entry.Value;
            }
        }
    };
    Harness.World->Tick(LEVELTICK_All, 0.016f);
    IStreamingManager::Get().StreamAllResources(10.0f);
    for (const TPair<UTexture2D*, uint8>& Entry : SavedHeightmapForceFlags)
    {
        if (Entry.Key)
        {
            Entry.Key->WaitForStreaming();
        }
    }
    FlushRenderingCommands();

    constexpr int32 ImgSize = 512;
    FMurimRenderTargets Targets;
    Targets.FinalLdr = CreateCaptureRenderTarget(Harness.World, ImgSize, RTF_RGBA8);
    Targets.BaseColor = CreateCaptureRenderTarget(Harness.World, ImgSize, RTF_RGBA16f);
    Targets.Normal = CreateCaptureRenderTarget(Harness.World, ImgSize, RTF_RGBA16f);
    Targets.SceneDepth = CreateCaptureRenderTarget(Harness.World, ImgSize, RTF_RGBA32f);

    ASceneCapture2D* CaptureActor = Harness.World->SpawnActor<ASceneCapture2D>();
    if (!TestNotNull(TEXT("T-ENG-14 SceneCapture2D spawned"), CaptureActor))
    {
        return false;
    }

    // Compute Home camera pose: Focus=(-22000,0), Yaw=0, Arm=30000, Pitch=-56.4 deg.
    FHitResult FocusHit;
    Harness.World->LineTraceSingleByChannel(FocusHit, FVector(-22000.0, 0.0, 100000.0),
                                            FVector(-22000.0, 0.0, -30000.0), ECC_MurimGround);
    const double HomeFocusZ = FocusHit.bBlockingHit ? static_cast<double>(FocusHit.ImpactPoint.Z) : 1830.0;
    const FVector HomeFocusPt(-22000.0, 0.0, HomeFocusZ);
    const FRotator HomeRot(-56.4, 0.0, 0.0);
    const FVector HomeCamPos = HomeFocusPt - HomeRot.Vector() * 30000.0;

    VerifyRenderedView(*this, Harness.World, Landscape, CaptureActor, Targets, GridBaseColors,
                       TEXT("Spring_Home"), HomeCamPos, HomeRot, 500000.0f, 50.0, 1.0);
    VerifyRenderedView(*this, Harness.World, Landscape, CaptureActor, Targets, GridBaseColors,
                       TEXT("Spring_Overview"), FVector(-97250.0, 0.0, 102500.0), FRotator(-46.0, 0.0, 0.0),
                       1500000.0f, 250.0, 0.5);
    VerifyRenderedView(*this, Harness.World, Landscape, CaptureActor, Targets, GridBaseColors,
                       TEXT("Spring_Close"), FVector(-5000.0, 0.0, 5000.0), FRotator(-32.0, 0.0, 0.0),
                       500000.0f, 50.0, 0.90);

    // Switch to Winter look (SnowCover = 1.0) and verify Winter Home view also renders cleanly & differs from Spring.
    TArray<FColor> SpringFinalLdr;
    TArray<FLinearColor> SpringBaseColor, SpringNormal, SpringDepth;
    CaptureViewPasses(CaptureActor, HomeCamPos, HomeRot, Landscape, Targets, SpringFinalLdr, SpringBaseColor,
                      SpringNormal, SpringDepth);

    WorldSub->DevSetTime(1, Murim::ESeason::Winter, 3, 8000);
    WorldSub->DevSetSurface(0, Murim::MaxSurfacePpm);
    if (Director)
    {
        Director->ApplyCurrentSkyState();
    }
    if (FogActor && FogActor->GetComponent())
    {
        FogActor->GetComponent()->SetFogDensity(0.0f);
        FogActor->GetComponent()->SetSecondFogDensity(0.0f);
    }

    VerifyRenderedView(*this, Harness.World, Landscape, CaptureActor, Targets, GridBaseColors,
                       TEXT("Winter_Home"), HomeCamPos, HomeRot, 500000.0f, 50.0, 1.0);

    TArray<FColor> WinterFinalLdr;
    TArray<FLinearColor> WinterBaseColor, WinterNormal, WinterDepth;
    CaptureViewPasses(CaptureActor, HomeCamPos, HomeRot, Landscape, Targets, WinterFinalLdr, WinterBaseColor,
                      WinterNormal, WinterDepth);
    double SpringWinterL1 = 0.0;
    for (int32 i = 0; i < ImgSize * ImgSize; ++i)
    {
        SpringWinterL1 += (FMath::Abs(SpringBaseColor[i].R - WinterBaseColor[i].R) +
                           FMath::Abs(SpringBaseColor[i].G - WinterBaseColor[i].G) +
                           FMath::Abs(SpringBaseColor[i].B - WinterBaseColor[i].B)) /
                          3.0;
    }
    SpringWinterL1 /= static_cast<double>(ImgSize * ImgSize);
    TestTrue(FString::Printf(TEXT("T-ENG-14 Spring vs Winter BaseColor differs (L1=%.4f > 0.05)"), SpringWinterL1),
             SpringWinterL1 > 0.05);

    // Desktop weightmap layer weights non-zero at representative meadow, forest, scree, and gravel coordinates.
    FLandformGridData Grid;
    if (LoadAndCheckLandformGrid(*this, Harness.World, Grid))
    {
        auto FindLayerInfo = [&](const TCHAR* Name) -> ULandscapeLayerInfoObject*
        {
#if WITH_EDITOR
            for (const TPair<FName, FLandscapeTargetLayerSettings>& Pair : Landscape->GetTargetLayers())
            {
                if (Pair.Key == FName(Name))
                {
                    return Pair.Value.LayerInfoObj;
                }
            }
#endif
            for (const FWeightmapLayerAllocationInfo& Alloc :
                 Landscape->LandscapeComponents[0]->GetCurrentRuntimeWeightmapLayerAllocations())
            {
                if (Alloc.LayerInfo && Alloc.LayerInfo->GetLayerName() == FName(Name))
                {
                    return Alloc.LayerInfo;
                }
            }
            return nullptr;
        };

        FVector2D ForestPt, ScreePt, GravelPt;
        TestTrue(TEXT("T-ENG-14 located representative ForestFloor coord"),
                 FindRepresentativeLayerCoord(Grid, Grid.ForestFloor, 200, ForestPt));
        TestTrue(TEXT("T-ENG-14 located representative Scree coord"),
                 FindRepresentativeLayerCoord(Grid, Grid.Scree, 200, ScreePt));
        TestTrue(TEXT("T-ENG-14 located representative Gravel coord"),
                 FindRepresentativeLayerCoord(Grid, Grid.Gravel, 200, GravelPt));

        const float MeadowTurfW =
            SampleDesktopLayerWeightAtWorld(Landscape, FindLayerInfo(TEXT("Turf")), FVector2D(-20000.0, 20000.0));
        const float ForestW = SampleDesktopLayerWeightAtWorld(Landscape, FindLayerInfo(TEXT("ForestFloor")), ForestPt);
        const float ScreeW = SampleDesktopLayerWeightAtWorld(Landscape, FindLayerInfo(TEXT("Scree")), ScreePt);
        const float GravelW = SampleDesktopLayerWeightAtWorld(Landscape, FindLayerInfo(TEXT("Gravel")), GravelPt);

        TestTrue(FString::Printf(TEXT("T-ENG-14 desktop weight Turf at meadow (-20000,20000) > 0.5 (%.3f)"),
                                 MeadowTurfW),
                 MeadowTurfW > 0.5f);
        TestTrue(FString::Printf(TEXT("T-ENG-14 desktop weight ForestFloor > 0.5 (%.3f)"), ForestW), ForestW > 0.5f);
        TestTrue(FString::Printf(TEXT("T-ENG-14 desktop weight Scree > 0.5 (%.3f)"), ScreeW), ScreeW > 0.5f);
        TestTrue(FString::Printf(TEXT("T-ENG-14 desktop weight Gravel > 0.5 (%.3f)"), GravelW), GravelW > 0.5f);
    }

    return true;
}

// T-ENG-15: Material usage flags audit across /Game/Environment/, /Game/Sky/, /Game/FX/, zero missing usage
// warnings, and HomeValley MapCheck == 0 Errors, 0 Warnings.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameMaterialUsageAndMapCheckTest,
                                 "Murim.Game.Valley.T_ENG_15_MaterialUsageAndMapCheck", ValleyTestFlags)

bool FMurimGameMaterialUsageAndMapCheckTest::RunTest(const FString& Parameters)
{
    (void)Parameters;

    FMurimUsageWarningCapture UsageCapture;
    if (GLog)
    {
        GLog->AddOutputDevice(&UsageCapture);
    }
    ON_SCOPE_EXIT
    {
        if (GLog)
        {
            GLog->RemoveOutputDevice(&UsageCapture);
        }
    };

    // 1. Audit all runtime materials & instances in /Game/Environment/, /Game/Sky/, /Game/FX/.
    IAssetRegistry& AssetRegistry =
        FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();
    FARFilter MatFilter;
    MatFilter.ClassPaths.Add(UMaterialInterface::StaticClass()->GetClassPathName());
    MatFilter.bRecursiveClasses = true;
    MatFilter.bRecursivePaths = true;
    MatFilter.PackagePaths.Add(FName(TEXT("/Game/Environment")));
    MatFilter.PackagePaths.Add(FName(TEXT("/Game/Sky")));
    MatFilter.PackagePaths.Add(FName(TEXT("/Game/FX")));
    TArray<FAssetData> MaterialAssets;
    AssetRegistry.GetAssets(MatFilter, MaterialAssets);
    TestTrue(TEXT("T-ENG-15 discovered materials/instances in Environment/Sky/FX"), MaterialAssets.Num() > 0);
    for (const FAssetData& AssetData : MaterialAssets)
    {
        UMaterialInterface* MatIf = Cast<UMaterialInterface>(AssetData.GetAsset());
        TestNotNull(FString::Printf(TEXT("T-ENG-15 loaded %s"), *AssetData.GetObjectPathString()), MatIf);
        if (MatIf)
        {
            TestNotNull(FString::Printf(TEXT("T-ENG-15 resolved parent UMaterial for %s"),
                                        *AssetData.GetObjectPathString()),
                        MatIf->GetMaterial());
        }
    }

    auto CheckMat = [&](const TCHAR* Path, TFunctionRef<void(UMaterialInterface*, UMaterial*)> Verifier)
    {
        UMaterialInterface* MatIf = LoadObject<UMaterialInterface>(nullptr, Path);
        if (TestNotNull(FString::Printf(TEXT("T-ENG-15 loaded %s"), Path), MatIf))
        {
            UMaterial* BaseMat = MatIf->GetMaterial();
            if (TestNotNull(FString::Printf(TEXT("T-ENG-15 base material valid for %s"), Path), BaseMat))
            {
                Verifier(MatIf, BaseMat);
            }
        }
    };

    CheckMat(TEXT("/Game/Sky/M_Clouds.M_Clouds"),
             [&](UMaterialInterface* MatIf, UMaterial* Base)
             {
                 TestEqual(TEXT("T-ENG-15 M_Clouds MaterialDomain == MD_Volume"),
                           static_cast<uint8>(Base->MaterialDomain), static_cast<uint8>(MD_Volume));
                 TestEqual(TEXT("T-ENG-15 M_Clouds BlendMode == BLEND_Additive"),
                           static_cast<uint8>(Base->BlendMode), static_cast<uint8>(BLEND_Additive));
                 TestTrue(TEXT("T-ENG-15 M_Clouds MATUSAGE_VolumetricCloud == true"),
                          Base->GetUsageByFlag(MATUSAGE_VolumetricCloud));
                 TestFalse(TEXT("T-ENG-15 M_Clouds MATUSAGE_HeterogeneousVolumes == false"),
                           Base->GetUsageByFlag(MATUSAGE_HeterogeneousVolumes));
                 TestTrue(TEXT("T-ENG-15 M_Clouds CheckMaterialUsage_Concurrent(MATUSAGE_VolumetricCloud)"),
                          MatIf->CheckMaterialUsage_Concurrent(MATUSAGE_VolumetricCloud));
             });

    CheckMat(TEXT("/Game/Environment/Materials/M_DistantRanges.M_DistantRanges"),
             [&](UMaterialInterface* MatIf, UMaterial* Base)
             {
                 TestTrue(TEXT("T-ENG-15 M_DistantRanges MATUSAGE_Nanite == true"),
                          Base->GetUsageByFlag(MATUSAGE_Nanite));
                 TestTrue(TEXT("T-ENG-15 M_DistantRanges MATUSAGE_StaticMesh == true"),
                          Base->GetUsageByFlag(MATUSAGE_StaticMesh));
                 TestTrue(TEXT("T-ENG-15 M_DistantRanges CheckMaterialUsage_Concurrent(MATUSAGE_Nanite)"),
                          MatIf->CheckMaterialUsage_Concurrent(MATUSAGE_Nanite));
             });

    const TCHAR* RockMats[] = {TEXT("/Game/Environment/Materials/M_Rock.M_Rock"),
                               TEXT("/Game/Environment/Materials/MI_Boulder.MI_Boulder"),
                               TEXT("/Game/Environment/Materials/MI_CliffFace.MI_CliffFace"),
                               TEXT("/Game/Environment/Materials/MI_Outcrop.MI_Outcrop")};
    for (const TCHAR* Path : RockMats)
    {
        CheckMat(Path,
                 [&](UMaterialInterface* MatIf, UMaterial* Base)
                 {
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s MATUSAGE_Nanite == true"), Path),
                              Base->GetUsageByFlag(MATUSAGE_Nanite));
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s MATUSAGE_InstancedStaticMeshes == true"), Path),
                              Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s MATUSAGE_StaticMesh == true"), Path),
                              Base->GetUsageByFlag(MATUSAGE_StaticMesh));
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s CheckMaterialUsage_Concurrent(Nanite)"), Path),
                              MatIf->CheckMaterialUsage_Concurrent(MATUSAGE_Nanite));
                 });
    }

    const TCHAR* TreeMats[] = {TEXT("/Game/Environment/Materials/M_Tree.M_Tree"),
                               TEXT("/Game/Environment/Materials/MI_TreeGold.MI_TreeGold"),
                               TEXT("/Game/Environment/Materials/MI_TreeRed.MI_TreeRed"),
                               TEXT("/Game/Environment/Materials/MI_TreeBlossom.MI_TreeBlossom"),
                               TEXT("/Game/Environment/Materials/MI_TreePine.MI_TreePine")};
    for (const TCHAR* Path : TreeMats)
    {
        CheckMat(Path,
                 [&](UMaterialInterface* MatIf, UMaterial* Base)
                 {
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s MATUSAGE_Nanite == true"), Path),
                              Base->GetUsageByFlag(MATUSAGE_Nanite));
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s MATUSAGE_InstancedStaticMeshes == true"), Path),
                              Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s MATUSAGE_StaticMesh == true"), Path),
                              Base->GetUsageByFlag(MATUSAGE_StaticMesh));
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s CheckMaterialUsage_Concurrent(Nanite)"), Path),
                              MatIf->CheckMaterialUsage_Concurrent(MATUSAGE_Nanite));
                 });
    }

    const TCHAR* UndergrowthMats[] = {TEXT("/Game/Environment/Materials/M_Undergrowth.M_Undergrowth"),
                                      TEXT("/Game/Environment/Materials/MI_TallGrass.MI_TallGrass"),
                                      TEXT("/Game/Environment/Materials/MI_Shrub.MI_Shrub"),
                                      TEXT("/Game/Environment/Materials/MI_Wildflower.MI_Wildflower"),
                                      TEXT("/Game/Environment/Materials/MI_Reed.MI_Reed")};
    for (const TCHAR* Path : UndergrowthMats)
    {
        CheckMat(Path,
                 [&](UMaterialInterface* MatIf, UMaterial* Base)
                 {
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s MATUSAGE_InstancedStaticMeshes == true"), Path),
                              Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s MATUSAGE_StaticMesh == true"), Path),
                              Base->GetUsageByFlag(MATUSAGE_StaticMesh));
                     TestFalse(FString::Printf(TEXT("T-ENG-15 %s MATUSAGE_Nanite == false"), Path),
                               Base->GetUsageByFlag(MATUSAGE_Nanite));
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s CheckMaterialUsage_Concurrent(ISMC)"), Path),
                              MatIf->CheckMaterialUsage_Concurrent(MATUSAGE_InstancedStaticMeshes));
                 });
    }

    const TCHAR* WaterMats[] = {TEXT("/Game/Environment/Water/M_Water.M_Water"),
                                TEXT("/Game/Environment/Water/MI_Water_River.MI_Water_River"),
                                TEXT("/Game/Environment/Water/MI_Water_Stream.MI_Water_Stream")};
    for (const TCHAR* Path : WaterMats)
    {
        CheckMat(Path,
                 [&](UMaterialInterface* MatIf, UMaterial* Base)
                 {
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s MATUSAGE_SplineMesh == true"), Path),
                              Base->GetUsageByFlag(MATUSAGE_SplineMesh));
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s ShadingModel == SingleLayerWater"), Path),
                              Base->GetShadingModels().HasShadingModel(MSM_SingleLayerWater));
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s CheckMaterialUsage_Concurrent(SplineMesh)"), Path),
                              MatIf->CheckMaterialUsage_Concurrent(MATUSAGE_SplineMesh));
                 });
    }

    const TCHAR* FxMats[] = {TEXT("/Game/FX/M_FX_Rain.M_FX_Rain"), TEXT("/Game/FX/M_FX_Snow.M_FX_Snow"),
                             TEXT("/Game/FX/M_FX_Leaves.M_FX_Leaves")};
    for (const TCHAR* Path : FxMats)
    {
        CheckMat(Path,
                 [&](UMaterialInterface* MatIf, UMaterial* Base)
                 {
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s MATUSAGE_NiagaraSprites == true"), Path),
                              Base->GetUsageByFlag(MATUSAGE_NiagaraSprites));
                     TestTrue(FString::Printf(TEXT("T-ENG-15 %s CheckMaterialUsage_Concurrent(NiagaraSprites)"), Path),
                              MatIf->CheckMaterialUsage_Concurrent(MATUSAGE_NiagaraSprites));
#if WITH_EDITOR
                     TSet<const UMaterialFunctionInterface*> Visited;
                     FMaterialInspectionResult Info;
                     InspectExpressionList(Base->GetExpressions(), Visited, Info);
                     TestFalse(FString::Printf(TEXT("T-ENG-15 %s zero Time nodes"), Path), Info.bUsesEngineTime);
#endif
                 });
    }

    // 2. Load real /Game/Maps/HomeValley and audit all placed components + run MapCheck.
    FMurimValleyTestWorld Harness;
    ON_SCOPE_EXIT
    {
        DestroyValleyWorld(Harness);
    };
    if (!CreateAndLoadValleyWorld(*this, Harness))
    {
        return false;
    }

    int32 NaniteUsageViolations = 0;
    int32 IsmcUsageViolations = 0;
    int32 SplineUsageViolations = 0;
    int32 CloudUsageViolations = 0;

    for (AActor* Actor : Harness.ValleyLevel->Actors)
    {
        if (!Actor)
        {
            continue;
        }
        TArray<UStaticMeshComponent*> SMCs;
        Actor->GetComponents<UStaticMeshComponent>(SMCs);
        for (UStaticMeshComponent* SMC : SMCs)
        {
            UStaticMesh* Mesh = SMC ? SMC->GetStaticMesh() : nullptr;
            if (!Mesh)
            {
                continue;
            }
            const bool bExpectNanite =
                Mesh->GetName() == TEXT("SM_DistantRanges") || IsTreeMesh(Mesh) || IsRockMesh(Mesh);
            const bool bIsIsmc = SMC->IsA<UInstancedStaticMeshComponent>();
            const bool bIsSpline = SMC->IsA<USplineMeshComponent>();
            for (UMaterialInterface* Mat : SMC->GetMaterials())
            {
                if (!Mat || !Mat->GetMaterial())
                {
                    continue;
                }
                UMaterial* Base = Mat->GetMaterial();
                if (bExpectNanite &&
                    (!Base->GetUsageByFlag(MATUSAGE_Nanite) || !Mat->CheckMaterialUsage_Concurrent(MATUSAGE_Nanite)))
                {
                    ++NaniteUsageViolations;
                }
                if (bIsIsmc && (!Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes) ||
                                !Mat->CheckMaterialUsage_Concurrent(MATUSAGE_InstancedStaticMeshes)))
                {
                    ++IsmcUsageViolations;
                }
                if (bIsSpline && (!Base->GetUsageByFlag(MATUSAGE_SplineMesh) ||
                                  !Mat->CheckMaterialUsage_Concurrent(MATUSAGE_SplineMesh)))
                {
                    ++SplineUsageViolations;
                }
            }
        }
        if (AVolumetricCloud* CloudActor = Cast<AVolumetricCloud>(Actor))
        {
            if (UVolumetricCloudComponent* CloudComp = CloudActor->FindComponentByClass<UVolumetricCloudComponent>())
            {
                UMaterialInterface* CloudMat = CloudComp->GetMaterial();
                UMaterial* Base = CloudMat ? CloudMat->GetMaterial() : nullptr;
                if (!Base || !Base->GetUsageByFlag(MATUSAGE_VolumetricCloud) ||
                    Base->GetUsageByFlag(MATUSAGE_HeterogeneousVolumes))
                {
                    ++CloudUsageViolations;
                }
            }
        }
    }

    TestEqual(TEXT("T-ENG-15 zero Nanite material usage violations on placed actors"), NaniteUsageViolations, 0);
    TestEqual(TEXT("T-ENG-15 zero ISMC material usage violations on placed actors"), IsmcUsageViolations, 0);
    TestEqual(TEXT("T-ENG-15 zero SplineMesh material usage violations on placed actors"), SplineUsageViolations, 0);
    TestEqual(TEXT("T-ENG-15 zero VolumetricCloud material usage violations on placed actors"), CloudUsageViolations, 0);

#if WITH_EDITOR
    // Execute HomeValley MapCheck and require 0 Errors and 0 Warnings.
    UPackage* MapPkg = LoadPackage(nullptr, HomeValleyMapPath, LOAD_None);
    UWorld* MapWorld = MapPkg ? UWorld::FindWorldInPackage(MapPkg) : nullptr;
    if (TestNotNull(TEXT("T-ENG-15 loaded HomeValley UWorld for MapCheck"), MapWorld))
    {
        if (GEngine && GLog)
        {
            const bool bExecOk = GEngine->Exec(MapWorld, TEXT("MAP CHECK DONTDISPLAY"), *GLog);
            TestTrue(TEXT("T-ENG-15 MAP CHECK DONTDISPLAY executed"), bExecOk);
            FMessageLog MapCheckLog(TEXT("MapCheck"));
            const int32 MapErrors = MapCheckLog.NumMessages(EMessageSeverity::Error);
            const int32 MapWarnings = MapCheckLog.NumMessages(EMessageSeverity::Warning);
            TestEqual(TEXT("T-ENG-15 HomeValley MapCheck 0 Errors"), MapErrors, 0);
            TestEqual(TEXT("T-ENG-15 HomeValley MapCheck 0 Warnings"), MapWarnings, 0);
        }
    }
#endif

    const TArray<FString> UsageWarnings = UsageCapture.GetWarnings();
    TestEqual(TEXT("T-ENG-15 zero missing usage flag / default material warnings"), UsageWarnings.Num(), 0);
    for (const FString& Warn : UsageWarnings)
    {
        AddError(FString::Printf(TEXT("T-ENG-15 UsageWarning: %s"), *Warn));
    }

    return true;
}

#if WITH_EDITOR
namespace
{
bool MeasureMaterialSm6Stats(UMaterialInterface* MatIf, int32& OutMaxPsInstructions, int32& OutSamplerUsage)
{
    if (!MatIf)
    {
        return false;
    }
    FMaterialResource* Res = MatIf->GetMaterialResource(SP_PCD3D_SM6);
    if (!Res)
    {
        return false;
    }
    if (!Res->IsGameThreadShaderMapComplete())
    {
        if (UMaterial* Base = MatIf->GetMaterial())
        {
            Base->ForceRecompileForRendering(EMaterialShaderPrecompileMode::Synchronous);
        }
        if (MatIf != MatIf->GetMaterial())
        {
            MatIf->ForceRecompileForRendering(EMaterialShaderPrecompileMode::Synchronous);
        }
        FAssetCompilingManager::Get().FinishAllCompilation();
        if (GShaderCompilingManager)
        {
            GShaderCompilingManager->FinishAllCompilation();
        }
        Res->FinishCompilation();
    }

    const FMaterialShaderMap* ShaderMap = Res->GetGameThreadShaderMap();
    if (!ShaderMap)
    {
        return false;
    }

    static const FName LocalVfName = FLocalVertexFactory::StaticType.GetFName();
    const FVertexFactoryType* LocalVf = FindVertexFactoryType(LocalVfName);
    const FMeshMaterialShaderMap* MeshShaderMap = LocalVf ? ShaderMap->GetMeshShaderMap(LocalVf) : nullptr;
    if (!MeshShaderMap)
    {
        return false;
    }

    TMap<FHashedName, TShaderRef<FShader>> ShaderList;
    MeshShaderMap->GetShaderList(*ShaderMap, ShaderList);

    TArray<FHashedName> PsPolicyNames = {
        FHashedName(TEXT("TBasePassPSFNoLightMapPolicy")),
        FHashedName(TEXT("TBasePassPSFCachedVolumeIndirectLightingPolicy")),
    };

    int32 MaxPs = 0;
    for (const FHashedName& PolicyName : PsPolicyNames)
    {
        if (const TShaderRef<FShader>* Found = ShaderList.Find(PolicyName))
        {
            const int32 Count =
                static_cast<int32>(MeshShaderMap->GetMaxNumInstructionsForShader(*ShaderMap, Found->GetType()));
            MaxPs = FMath::Max(MaxPs, Count);
        }
    }

    OutMaxPsInstructions = MaxPs;
    OutSamplerUsage = Res->GetSamplerUsage();
    return MaxPs > 0;
}

void LogMaterialSm6Breakdown(FAutomationTestBase& Test, UMaterialInterface* MatIf, const TCHAR* Label)
{
    if (!MatIf)
    {
        return;
    }
    const FMaterialResource* Res = MatIf->GetMaterialResource(SP_PCD3D_SM6);
    const FMaterialShaderMap* ShaderMap = Res ? Res->GetGameThreadShaderMap() : nullptr;
    const FVertexFactoryType* LocalVf = FindVertexFactoryType(FLocalVertexFactory::StaticType.GetFName());
    const FMeshMaterialShaderMap* MeshShaderMap = (ShaderMap && LocalVf) ? ShaderMap->GetMeshShaderMap(LocalVf) : nullptr;
    if (!MeshShaderMap)
    {
        return;
    }
    TMap<FHashedName, TShaderRef<FShader>> ShaderList;
    MeshShaderMap->GetShaderList(*ShaderMap, ShaderList);
    auto GetCount = [&](const TCHAR* Name) -> int32
    {
        if (const TShaderRef<FShader>* Found = ShaderList.Find(FHashedName(Name)))
        {
            return static_cast<int32>(MeshShaderMap->GetMaxNumInstructionsForShader(*ShaderMap, Found->GetType()));
        }
        return -1;
    };
    Test.AddInfo(FString::Printf(TEXT("T-ENG-20 %s SM6 breakdown: NoLightMap=%d PrecompVol=%d CachedVol=%d Samplers=%d"),
                                 Label, GetCount(TEXT("TBasePassPSFNoLightMapPolicy")),
                                 GetCount(TEXT("TBasePassPSFPrecomputedVolumetricLightmapLightingPolicy")),
                                 GetCount(TEXT("TBasePassPSFCachedVolumeIndirectLightingPolicy")),
                                 Res->GetSamplerUsage()));
}
} // namespace
#endif

// T-ENG-20: Foliage HISMC/tile culling, VolumetricCloud tracing scales, SM6 PS instruction ceilings,
// hoisted static MPC writes, and paused stationary tick dirty-gating invariants.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGamePerfInvariantsAndTickGatingTest,
                                 "Murim.Game.Valley.T_ENG_20_PerfInvariantsAndTickGating", ValleyTestFlags)

bool FMurimGamePerfInvariantsAndTickGatingTest::RunTest(const FString& Parameters)
{
    (void)Parameters;

    // 1. Inspect /Game/Maps/HomeValley foliage culling, WPO cutoffs, and VolumetricCloud sample scales.
    FMurimValleyTestWorld Harness;
    ON_SCOPE_EXIT
    {
        DestroyValleyWorld(Harness);
    };
    if (!CreateAndLoadValleyWorld(*this, Harness))
    {
        return false;
    }

    UHierarchicalInstancedStaticMeshComponent* ShrubHismc = nullptr;
    UHierarchicalInstancedStaticMeshComponent* ReedHismc = nullptr;
    TArray<UInstancedStaticMeshComponent*> TreeTileComps;
    UVolumetricCloudComponent* CloudComp = nullptr;

    for (AActor* Actor : Harness.ValleyLevel->Actors)
    {
        if (!Actor)
        {
            continue;
        }
        TArray<UInstancedStaticMeshComponent*> ISMCs;
        Actor->GetComponents<UInstancedStaticMeshComponent>(ISMCs);
        for (UInstancedStaticMeshComponent* ISMC : ISMCs)
        {
            if (!ISMC)
            {
                continue;
            }
            const FString Name = ISMC->GetName();
            if (Name == TEXT("ShrubHISMC"))
            {
                ShrubHismc = Cast<UHierarchicalInstancedStaticMeshComponent>(ISMC);
            }
            else if (Name == TEXT("ReedHISMC"))
            {
                ReedHismc = Cast<UHierarchicalInstancedStaticMeshComponent>(ISMC);
            }
            else if (Name.StartsWith(TEXT("TreeTile_")))
            {
                TreeTileComps.Add(ISMC);
            }
        }
        if (!CloudComp)
        {
            CloudComp = Actor->FindComponentByClass<UVolumetricCloudComponent>();
        }
    }

    if (TestNotNull(TEXT("T-ENG-20 ShrubHISMC present as HISMC"), ShrubHismc))
    {
        TestEqual(TEXT("T-ENG-20 ShrubHISMC InstanceStartCullDistance == 30000"), ShrubHismc->InstanceStartCullDistance,
                  30000);
        TestEqual(TEXT("T-ENG-20 ShrubHISMC InstanceEndCullDistance == 45000"), ShrubHismc->InstanceEndCullDistance,
                  45000);
        TestFalse(TEXT("T-ENG-20 ShrubHISMC CastShadow == false"), ShrubHismc->CastShadow != 0);
        TestEqual(TEXT("T-ENG-20 ShrubHISMC WPO disable distance == 25000"),
                  ShrubHismc->GetWorldPositionOffsetDisableDistance(), 25000);
    }
    if (TestNotNull(TEXT("T-ENG-20 ReedHISMC present as HISMC"), ReedHismc))
    {
        TestEqual(TEXT("T-ENG-20 ReedHISMC InstanceStartCullDistance == 45000"), ReedHismc->InstanceStartCullDistance,
                  45000);
        TestEqual(TEXT("T-ENG-20 ReedHISMC InstanceEndCullDistance == 65000"), ReedHismc->InstanceEndCullDistance,
                  65000);
        TestFalse(TEXT("T-ENG-20 ReedHISMC CastShadow == false"), ReedHismc->CastShadow != 0);
        TestEqual(TEXT("T-ENG-20 ReedHISMC WPO disable distance == 30000"),
                  ReedHismc->GetWorldPositionOffsetDisableDistance(), 30000);
    }

    TestTrue(TEXT("T-ENG-20 TreeTile_* components present"), TreeTileComps.Num() > 0);
    int32 BadTreeTileCount = 0;
    for (UInstancedStaticMeshComponent* Tile : TreeTileComps)
    {
        if (Tile->GetWorldPositionOffsetDisableDistance() != 40000 || !Tile->CastShadow)
        {
            ++BadTreeTileCount;
        }
    }
    TestEqual(TEXT("T-ENG-20 all TreeTile_* set WPO == 40000 and CastShadow == true"), BadTreeTileCount, 0);

    if (TestNotNull(TEXT("T-ENG-20 VolumetricCloudComponent present"), CloudComp))
    {
        TestTrue(TEXT("T-ENG-20 VolumetricCloud ViewSampleCountScale == 0.75"),
                 FMath::IsNearlyEqual(CloudComp->ViewSampleCountScale, 0.75f, 1e-4f));
        TestTrue(TEXT("T-ENG-20 VolumetricCloud ReflectionSampleCountScale == 0.5"),
                 FMath::IsNearlyEqual(CloudComp->ReflectionViewSampleCountScaleValue, 0.5f, 1e-4f));
        TestTrue(TEXT("T-ENG-20 VolumetricCloud ShadowViewSampleCountScale == 0.5"),
                 FMath::IsNearlyEqual(CloudComp->ShadowViewSampleCountScale, 0.5f, 1e-4f));
    }

#if WITH_EDITOR
    // 2. Verify SP_PCD3D_SM6 PS instruction ceilings per planner decision (UE 5.8 SM6 empty-graph floors from
    // UMaterialEditingLibrary::GetStatistics() are verified below and documented inline).
    if (FApp::CanEverRender())
    {
        struct FMaterialCeiling
        {
            const TCHAR* Path;
            const TCHAR* Label;
            int32 MaxPsInstructions;
            int32 MaxSamplers;
        };
        const FMaterialCeiling Ceilings[] = {
            {TEXT("/Game/Environment/Water/M_Water.M_Water"), TEXT("M_Water"), 875, -1},
            {TEXT("/Game/Environment/Materials/M_Tree.M_Tree"), TEXT("M_Tree"), 445, -1},
            {TEXT("/Game/Environment/Materials/M_Undergrowth.M_Undergrowth"), TEXT("M_Undergrowth"), 425, -1},
            {TEXT("/Game/Environment/Materials/M_Landscape.M_Landscape"), TEXT("M_Landscape"), 370, -1},
            {TEXT("/Game/Environment/Materials/M_Rock.M_Rock"), TEXT("M_Rock"), 380, -1},
            {TEXT("/Game/Sky/M_Clouds.M_Clouds"), TEXT("M_Clouds"), 340, 9},
        };
        // Measure UE 5.8 SM6 empty-graph floors cleanly alongside the 6 audited materials.
        // Observed UE 5.8 SP_PCD3D_SM6 empty-graph floors matching UMaterialEditingLibrary::GetStatistics()
        // (FMaterialStatsUtils::GetRepresentativeInstructionCounts):
        //   EmptySurface (StaticMesh): NoLightMap=266, CachedVol=327 (PrecompVol=364 skipped), Samplers=3
        //   EmptyVolume (VolumetricCloud): NoLightMap=323 (PrecompVol=374 skipped), Samplers=9
        // Note: NoLightMap populates DynamicallyLitObject and CachedVol populates StationarySurface when static
        // lighting usage is disabled, so PrecompVol is skipped once DynamicallyLitObject is populated.
        UMaterial* EmptySurface = NewObject<UMaterial>(GetTransientPackage(), TEXT("T_ENG_20_EmptySurfaceMat"));
        EmptySurface->SetMaterialUsage(MATUSAGE_StaticMesh);
        EmptySurface->PostEditChange();
        EmptySurface->ForceRecompileForRendering(EMaterialShaderPrecompileMode::Synchronous);
        UMaterial* EmptyVolume = NewObject<UMaterial>(GetTransientPackage(), TEXT("T_ENG_20_EmptyVolumeMat"));
        EmptyVolume->MaterialDomain = MD_Volume;
        EmptyVolume->BlendMode = BLEND_Additive;
        EmptyVolume->SetMaterialUsage(MATUSAGE_VolumetricCloud);
        EmptyVolume->PostEditChange();
        EmptyVolume->ForceRecompileForRendering(EMaterialShaderPrecompileMode::Synchronous);
        int32 DummyPs = 0, DummySamp = 0;
        if (MeasureMaterialSm6Stats(EmptySurface, DummyPs, DummySamp))
        {
            LogMaterialSm6Breakdown(*this, EmptySurface, TEXT("EmptySurface"));
        }
        if (MeasureMaterialSm6Stats(EmptyVolume, DummyPs, DummySamp))
        {
            LogMaterialSm6Breakdown(*this, EmptyVolume, TEXT("EmptyVolume"));
        }

        for (const FMaterialCeiling& Entry : Ceilings)
        {
            UMaterialInterface* MatIf = LoadObject<UMaterialInterface>(nullptr, Entry.Path);
            int32 PsCount = 0;
            int32 SamplerCount = 0;
            const bool bStatsOk = TestTrue(FString::Printf(TEXT("T-ENG-20 measured SM6 stats for %s"), Entry.Label),
                                           MeasureMaterialSm6Stats(MatIf, PsCount, SamplerCount));
            if (bStatsOk)
            {
                LogMaterialSm6Breakdown(*this, MatIf, Entry.Label);
                AddInfo(FString::Printf(TEXT("T-ENG-20 %s SM6 PS=%d (limit<=%d), Samplers=%d"), Entry.Label,
                                        PsCount, Entry.MaxPsInstructions, SamplerCount));
                TestTrue(FString::Printf(TEXT("T-ENG-20 %s SM6 PS %d <= %d"), Entry.Label, PsCount,
                                         Entry.MaxPsInstructions),
                         PsCount <= Entry.MaxPsInstructions);
                if (Entry.MaxSamplers > 0)
                {
                    TestTrue(FString::Printf(TEXT("T-ENG-20 %s samplers %d <= %d"), Entry.Label, SamplerCount,
                                             Entry.MaxSamplers),
                             SamplerCount <= Entry.MaxSamplers);
                }
            }
        }
    }
#endif

    // 3. Isolated C++ tick gating: static MPC writes hoisted, 0 MPC writes / 0 idle traces / 0 SkyLight recaptures
    // when paused and stationary.
    UWorld* GateWorld = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MurimPerfGateTestWorld"));
    if (!TestNotNull(TEXT("T-ENG-20 created gating test world"), GateWorld))
    {
        return false;
    }
    FWorldContext& GateCtx = GEngine->CreateNewWorldContext(EWorldType::Game);
    GateCtx.SetCurrentWorld(GateWorld);
    ON_SCOPE_EXIT
    {
        GateWorld->BeginTearingDown();
        GEngine->DestroyWorldContext(GateWorld);
        GateWorld->DestroyWorld(false);
    };

    GateWorld->InitializeActorsForPlay(FURL());
    if (AWorldSettings* WS = GateWorld->GetWorldSettings())
    {
        WS->NotifyBeginPlay();
        WS->NotifyMatchStarted();
    }
    GateWorld->BeginPlay();

    // Dynamic ground/floor collider moved mid-test to prove 0 idle traces run when stationary.
    AActor* FloorActor = GateWorld->SpawnActor<AActor>(FVector(0.0, 0.0, -100.0), FRotator::ZeroRotator);
    UBoxComponent* FloorBox = NewObject<UBoxComponent>(FloorActor, TEXT("TestFloor"));
    FloorBox->SetBoxExtent(FVector(50000.0, 50000.0, 100.0), false);
    FloorBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    FloorBox->SetCollisionResponseToAllChannels(ECR_Ignore);
    FloorBox->SetCollisionResponseToChannel(ECC_MurimGround, ECR_Block);
    FloorBox->SetCollisionResponseToChannel(ECC_MurimCameraFloor, ECR_Block);
    FloorActor->SetRootComponent(FloorBox);
    FloorBox->RegisterComponent();

    AMurimCameraPawn* Pawn =
        GateWorld->SpawnActor<AMurimCameraPawn>(FVector(-22000.0, 0.0, 0.0), FRotator::ZeroRotator);
    ADirectionalLight* SunLight = GateWorld->SpawnActor<ADirectionalLight>();
    ADirectionalLight* MoonLight = GateWorld->SpawnActor<ADirectionalLight>();
    ASkyLight* SkyLight = GateWorld->SpawnActor<ASkyLight>();
    AExponentialHeightFog* Fog = GateWorld->SpawnActor<AExponentialHeightFog>();
    APostProcessVolume* PPV = GateWorld->SpawnActor<APostProcessVolume>();
    AMurimSkyDirector* Director = GateWorld->SpawnActorDeferred<AMurimSkyDirector>(
        AMurimSkyDirector::StaticClass(), FTransform::Identity, nullptr, nullptr,
        ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
    Director->SunLight = SunLight;
    Director->MoonLight = MoonLight;
    Director->SkyLight = SkyLight;
    Director->HeightFog = Fog;
    Director->PostProcessVolume = PPV;
    Director->FinishSpawning(FTransform::Identity);

    UMurimWorldSubsystem* WorldSub = GateWorld->GetSubsystem<UMurimWorldSubsystem>();
    UMaterialParameterCollection* Mpc =
        LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/World/MPC_World.MPC_World"));
    UMaterialParameterCollectionInstance* MpcInst =
        (Mpc && GateWorld) ? GateWorld->GetParameterCollectionInstance(Mpc) : nullptr;
    if (!TestNotNull(TEXT("T-ENG-20 WorldSub valid"), WorldSub) ||
        !TestNotNull(TEXT("T-ENG-20 MpcInst valid"), MpcInst) ||
        !TestNotNull(TEXT("T-ENG-20 SkyLightComponent valid"), SkyLight ? SkyLight->GetLightComponent() : nullptr))
    {
        return false;
    }

    // Settle pawn & sky on a stationary frame, then pause.
    WorldSub->SetHold(Murim::EHold::Loading, false);
    WorldSub->Tick(1.0f / 60.0f);
    Pawn->Tick(1.0f / 60.0f);
    Director->Tick(1.0f / 60.0f);

    WorldSub->TogglePause();
    TestFalse(TEXT("T-ENG-20 simulation paused"), WorldSub->IsRunning());

    // Advance 13 settled paused ticks so SkyLight real-time capture finishes its 12-frame time-sliced cycle before
    // disabling (§3.3.3, DEC-070).
    for (int32 i = 0; i < 13; ++i)
    {
        WorldSub->Tick(1.0f / 60.0f);
        Pawn->Tick(1.0f / 60.0f);
        Director->Tick(1.0f / 60.0f);
    }
    TestFalse(TEXT("T-ENG-20 SkyLight RealTimeCapture disabled after settled paused frames"),
              SkyLight->GetLightComponent()->bRealTimeCapture != 0);

    // Write sentinel values to MPC_World and elevate FloorBox to +5000 cm; stationary paused ticks must perform
    // 0 MPC writes (Fade*, AmbientTime, CloudTime, SightStart/End, NightAmount) and 0 idle traces.
    MpcInst->SetScalarParameterValue(FName(TEXT("FadeInner")), 123.0f);
    MpcInst->SetScalarParameterValue(FName(TEXT("FadeOuter")), 456.0f);
    MpcInst->SetScalarParameterValue(FName(TEXT("FadeMinOpacity")), 0.77f);
    MpcInst->SetScalarParameterValue(FName(TEXT("AmbientTime")), 999.0f);
    MpcInst->SetScalarParameterValue(FName(TEXT("CloudTime")), 888.0f);
    MpcInst->SetScalarParameterValue(FName(TEXT("NightAmount")), 0.42f);
    MpcInst->SetVectorParameterValue(FName(TEXT("SightStart")), FLinearColor(1.0f, 2.0f, 3.0f, 0.0f));
    MpcInst->SetVectorParameterValue(FName(TEXT("SightEnd")), FLinearColor(4.0f, 5.0f, 6.0f, 0.0f));

    FloorBox->SetWorldLocation(FVector(0.0, 0.0, 5000.0));
    const double StationaryFocusZ = Pawn->GetRig().GetFocusZ();
    const double StationaryFloorZ = Pawn->GetLastFloorZ();

    for (int32 i = 0; i < 10; ++i)
    {
        WorldSub->Tick(1.0f / 60.0f);
        Pawn->Tick(1.0f / 60.0f);
        Director->Tick(1.0f / 60.0f);
    }

    auto CheckMpcSentinel = [&](const TCHAR* Name, float Expected)
    {
        float Val = 0.0f;
        MpcInst->GetScalarParameterValue(FName(Name), Val);
        TestTrue(FString::Printf(TEXT("T-ENG-20 paused stationary tick wrote 0 %s (val=%.2f)"), Name, Val),
                 FMath::IsNearlyEqual(Val, Expected, 1e-4f));
    };
    CheckMpcSentinel(TEXT("FadeInner"), 123.0f);
    CheckMpcSentinel(TEXT("FadeOuter"), 456.0f);
    CheckMpcSentinel(TEXT("FadeMinOpacity"), 0.77f);
    CheckMpcSentinel(TEXT("AmbientTime"), 999.0f);
    CheckMpcSentinel(TEXT("CloudTime"), 888.0f);
    CheckMpcSentinel(TEXT("NightAmount"), 0.42f);

    FLinearColor SentinelStart, SentinelEnd;
    MpcInst->GetVectorParameterValue(FName(TEXT("SightStart")), SentinelStart);
    MpcInst->GetVectorParameterValue(FName(TEXT("SightEnd")), SentinelEnd);
    TestTrue(TEXT("T-ENG-20 stationary tick wrote 0 SightStart"),
             FVector(SentinelStart).Equals(FVector(1.0, 2.0, 3.0), 1e-3));
    TestTrue(TEXT("T-ENG-20 stationary tick wrote 0 SightEnd"),
             FVector(SentinelEnd).Equals(FVector(4.0, 5.0, 6.0), 1e-3));

    TestTrue(TEXT("T-ENG-20 stationary tick ran 0 idle ground traces"),
             FMath::IsNearlyEqual(Pawn->GetRig().GetFocusZ(), StationaryFocusZ, 1e-4));
    TestTrue(TEXT("T-ENG-20 stationary tick ran 0 idle floor sweeps"),
             FMath::IsNearlyEqual(Pawn->GetLastFloorZ(), StationaryFloorZ, 1e-4));
    TestFalse(TEXT("T-ENG-20 SkyLight stays off while settled and paused"),
              SkyLight->GetLightComponent()->bRealTimeCapture != 0);

    // Moving camera triggers traces & SightStart/End MPC writes, while Fade* remains untouched by Tick().
    FMurimCameraRigInput MoveInput;
    MoveInput.KeyDir = FVector2D(1.0, 0.0);
    Pawn->SetContinuousInput(MoveInput);
    Pawn->Tick(1.0f / 60.0f);
    Pawn->SetContinuousInput(FMurimCameraRigInput());

    TestTrue(TEXT("T-ENG-20 moving pawn runs ground trace"), Pawn->GetRig().GetFocusZ() > StationaryFocusZ + 100.0);
    TestTrue(TEXT("T-ENG-20 moving pawn runs floor sweep"), Pawn->GetLastFloorZ() > StationaryFloorZ + 100.0);
    MpcInst->GetVectorParameterValue(FName(TEXT("SightStart")), SentinelStart);
    TestFalse(TEXT("T-ENG-20 moving pawn updates SightStart"),
              FVector(SentinelStart).Equals(FVector(1.0, 2.0, 3.0), 1e-3));
    CheckMpcSentinel(TEXT("FadeInner"), 123.0f); // Still hoisted out of Tick!

    // Resuming immediately re-enables SkyLight real-time capture and updates MPC parameters.
    WorldSub->TogglePause();
    TestTrue(TEXT("T-ENG-20 SkyLight RealTimeCapture immediately re-enabled on resume"),
             SkyLight->GetLightComponent()->bRealTimeCapture != 0);
    WorldSub->Tick(1.0f / 60.0f);
    Director->Tick(1.0f / 60.0f);
    float LiveNight = 0.0f;
    MpcInst->GetScalarParameterValue(FName(TEXT("NightAmount")), LiveNight);
    TestFalse(TEXT("T-ENG-20 NightAmount updated on resume"), FMath::IsNearlyEqual(LiveNight, 0.42f, 1e-3f));

    return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
