#include "MurimCityAssemblyLibrary.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "EditorLevelUtils.h"
#include "Engine/CollisionProfile.h"
#include "Engine/Level.h"
#include "Engine/LevelStreaming.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "FileHelpers.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "MeshReductionSettings.h"
#include "Misc/PackageName.h"
#include "PhysicsEngine/BodySetup.h"
#include "SceneTypes.h"
#include "StaticMeshCompiler.h"

namespace
{
constexpr int32 CustomFloatsPerInstance = 3;
constexpr int32 DarkWindowsDataIndex = 1;
constexpr int32 ShelteredDataIndex = 3;
constexpr float CullFadeStart = 0.85f;
constexpr int32 FoliageLodCount = 4;

bool ConfigureFoliageLods(UStaticMesh& Mesh, const FMurimMeshSetup& Setup)
{
	if (Setup.bNanite || !Setup.bFoliage)
	{
		const bool bChanged = Mesh.GetNumSourceModels() != 1 || !Mesh.GetAutoComputeLODScreenSize();
		if (Mesh.GetNumSourceModels() != 1)
		{
			Mesh.SetNumSourceModels(1);
		}
		Mesh.SetAutoComputeLODScreenSize(true);
		return bChanged;
	}
	static constexpr float LodPercent[FoliageLodCount] = {1.0f, 0.45f, 0.20f, 0.08f};
	static constexpr float LodScreenSize[FoliageLodCount] = {1.0f, 0.45f, 0.22f, 0.10f};
	bool bChanged = Mesh.GetNumSourceModels() != FoliageLodCount || Mesh.GetAutoComputeLODScreenSize();
	if (!bChanged)
	{
		for (int32 LodIdx = 0; LodIdx < FoliageLodCount; ++LodIdx)
		{
			const FStaticMeshSourceModel& Existing = Mesh.GetSourceModel(LodIdx);
			if (!FMath::IsNearlyEqual(Existing.ReductionSettings.PercentTriangles, LodPercent[LodIdx], 1e-4f) ||
			    !FMath::IsNearlyEqual(Existing.ScreenSize.Default, LodScreenSize[LodIdx], 1e-4f))
			{
				bChanged = true;
				break;
			}
		}
	}
	const FMeshBuildSettings BaseBuild = Mesh.GetSourceModel(0).BuildSettings;
	Mesh.SetNumSourceModels(FoliageLodCount);
	Mesh.SetAutoComputeLODScreenSize(false);
	for (int32 LodIdx = 0; LodIdx < FoliageLodCount; ++LodIdx)
	{
		FStaticMeshSourceModel& Model = Mesh.GetSourceModel(LodIdx);
		if (LodIdx > 0)
		{
			Model.BuildSettings = BaseBuild;
		}
		Model.ReductionSettings.BaseLODModel = 0;
		Model.ReductionSettings.TerminationCriterion = EStaticMeshReductionTerimationCriterion::Triangles;
		Model.ReductionSettings.PercentTriangles = LodPercent[LodIdx];
		Model.ScreenSize.Default = LodScreenSize[LodIdx];
	}
	return bChanged;
}

void ConfigureBatchRendering(UInstancedStaticMeshComponent& Batch, const FMurimBatchOptions& Options)
{
	Batch.SetCollisionProfileName(Options.CollisionProfile);
	Batch.SetCanEverAffectNavigation(false);
	Batch.SetCastShadow(Options.bCastShadow);
	Batch.bAffectDistanceFieldLighting = Options.bAffectIndirect;
	Batch.bAffectDynamicIndirectLighting = Options.bAffectIndirect;
	Batch.bEvaluateWorldPositionOffset = (Options.WindDistanceCm > 0);
	Batch.WorldPositionOffsetDisableDistance = Options.WindDistanceCm;
	Batch.ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
	if (Options.CullDistanceCm > 0)
	{
		const int32 StartCull =
		    (Options.StartCullDistanceCm > 0 && Options.StartCullDistanceCm < Options.CullDistanceCm)
		        ? Options.StartCullDistanceCm
		        : FMath::RoundToInt(Options.CullDistanceCm * CullFadeStart);
		Batch.SetCullDistances(StartCull, Options.CullDistanceCm);
	}
	Batch.SetDefaultCustomPrimitiveDataFloat(DarkWindowsDataIndex, Options.bDarkWindows ? 1.0f : 0.0f);
	Batch.SetDefaultCustomPrimitiveDataFloat(ShelteredDataIndex, Options.bDry ? 1.0f : 0.0f);
	Batch.SetNumCustomDataFloats(CustomFloatsPerInstance);
}

UInstancedStaticMeshComponent* AddInstanceComponentToActor(AActor* Owner, USceneComponent* Parent,
                                                           const FMurimBatchEntry& Entry, int32 Index)
{
	if (!Owner || !Entry.Mesh || Entry.Transforms.IsEmpty() ||
	    Entry.CustomData.Num() != Entry.Transforms.Num() * CustomFloatsPerInstance)
	{
		return nullptr;
	}
	FBox Extent(ForceInit);
	for (const FTransform& Transform : Entry.Transforms)
	{
		Extent += Transform.GetLocation();
	}
	const FVector Center = Extent.GetCenter();

	// The hierarchical tree only helps meshes that cannot use Nanite, since the scene culls the others per cluster.
	UClass* const Kind = Entry.Mesh->IsNaniteEnabled() ? UInstancedStaticMeshComponent::StaticClass()
	                                                   : UHierarchicalInstancedStaticMeshComponent::StaticClass();
	const FName CompName =
	    Entry.ComponentName.IsNone() ? FName(*FString::Printf(TEXT("Instances_%d"), Index)) : Entry.ComponentName;
	UInstancedStaticMeshComponent* const Batch =
	    NewObject<UInstancedStaticMeshComponent>(Owner, Kind, CompName, RF_Transactional);
	Batch->SetMobility(EComponentMobility::Static);
	if (Parent)
	{
		Batch->SetupAttachment(Parent);
		Batch->SetRelativeLocation(Center - Parent->GetComponentLocation());
	}
	else
	{
		Batch->SetWorldLocation(Center);
		Owner->SetRootComponent(Batch);
	}
	Owner->AddInstanceComponent(Batch);
	Batch->SetStaticMesh(Entry.Mesh);
	ConfigureBatchRendering(*Batch, Entry.Options);
	Batch->RegisterComponent();
	Batch->AddInstances(Entry.Transforms, false, true);
	for (int32 Idx = 0; Idx < Entry.Transforms.Num(); ++Idx)
	{
		Batch->SetCustomData(Idx,
		                     MakeArrayView(&Entry.CustomData[Idx * CustomFloatsPerInstance], CustomFloatsPerInstance),
		                     Idx + 1 == Entry.Transforms.Num());
	}
	return Batch;
}
struct FMurimFallbackChoice
{
	ENaniteFallbackTarget Target = ENaniteFallbackTarget::Auto;
	float Percent = 1.0f;
};

FMurimFallbackChoice ResolveNaniteFallback(const FMurimMeshSetup& Setup)
{
	if (Setup.bNanite && (Setup.bDisableCollision || Setup.bSimpleCollisionOnly))
	{
		// Nothing collides against or rasterises the fallback of these meshes, so keep it minimal
		// (0.0 = no triangles beyond the builder's root cluster) instead of a dead full-detail copy.
		return {ENaniteFallbackTarget::PercentTriangles, 0.0f};
	}
	if (Setup.FallbackShare > 0.0f)
	{
		return {ENaniteFallbackTarget::PercentTriangles, FMath::Clamp(Setup.FallbackShare, 0.0f, 1.0f)};
	}
	return {};
}

bool ApplyMeshRenderSettings(UStaticMesh& Mesh, const FMurimMeshSetup& Setup)
{
	const float TargetDfScale = FMath::Max(0.0f, Setup.DistanceFieldScale);
	const bool bTargetTwoSidedDf = Setup.bFoliage && TargetDfScale > 0.0f;
	const ENaniteShapePreservation TargetPreservation =
	    Setup.bFoliage ? ENaniteShapePreservation::PreserveArea : ENaniteShapePreservation::None;
	const FMurimFallbackChoice Fallback = ResolveNaniteFallback(Setup);
	const ENaniteFallbackTarget TargetFallback = Fallback.Target;
	const float TargetFallbackPercent = Fallback.Percent;

	FMeshBuildSettings& Build = Mesh.GetSourceModel(0).BuildSettings;
	FMeshNaniteSettings Nanite = Mesh.GetNaniteSettings();

	const bool bBuildUnchanged = !Build.bRecomputeNormals && Build.bRecomputeTangents && Build.bUseMikkTSpace &&
	                             !Build.bGenerateLightmapUVs && Build.bUseFullPrecisionUVs == Setup.bFullPrecisionUVs &&
	                             FMath::IsNearlyEqual(Build.DistanceFieldResolutionScale, TargetDfScale, 1e-4f) &&
	                             Build.bGenerateDistanceFieldAsIfTwoSided == bTargetTwoSidedDf;
	const bool bNaniteUnchanged =
	    Nanite.bEnabled == Setup.bNanite && Nanite.ShapePreservation == TargetPreservation &&
	    Nanite.FallbackTarget == TargetFallback &&
	    FMath::IsNearlyEqual(Nanite.FallbackPercentTriangles, TargetFallbackPercent, 1e-4f);

	Build.bRecomputeNormals = false;
	Build.bRecomputeTangents = true;
	Build.bUseMikkTSpace = true;
	Build.bGenerateLightmapUVs = false;
	Build.bUseFullPrecisionUVs = Setup.bFullPrecisionUVs;
	Build.DistanceFieldResolutionScale = TargetDfScale;
	Build.bGenerateDistanceFieldAsIfTwoSided = bTargetTwoSidedDf;

	Nanite.bEnabled = Setup.bNanite;
	Nanite.ShapePreservation = TargetPreservation;
	Nanite.FallbackTarget = TargetFallback;
	Nanite.FallbackPercentTriangles = TargetFallbackPercent;
	Mesh.SetNaniteSettings(Nanite);
	return !(bBuildUnchanged && bNaniteUnchanged);
}

ECollisionTraceFlag ResolveCollisionTraceFlag(const FMurimMeshSetup& Setup)
{
	if (Setup.bDisableCollision || Setup.bSimpleCollisionOnly)
	{
		return CTF_UseSimpleAsComplex;
	}
	return Setup.bComplexCollision ? CTF_UseComplexAsSimple : CTF_UseDefault;
}

void ApplyMeshCollisionAndMaterials(UStaticMesh& Mesh, const FMurimMeshSetup& Setup)
{
	Mesh.CreateBodySetup();
	if (UBodySetup* const Body = Mesh.GetBodySetup())
	{
		Body->Modify();
		// Crossings never mirrors mesh instances or queries Hit.FaceIndex, so drop mirrored hulls and face remap.
		Body->bGenerateMirroredCollision = false;
		Body->bSupportFaceRemapOnMeshBVH = false;
		Body->bNeverNeedsCookedCollisionData = Setup.bDisableCollision;
		if (Setup.bDisableCollision)
		{
			Body->AggGeom.EmptyElements();
		}
		Body->CollisionTraceFlag = ResolveCollisionTraceFlag(Setup);
		Body->InvalidatePhysicsData();
	}

	// No NavMesh or AI navigation exists in MurimGame; drop UNavCollision cooking and PostLoad serialization.
	Mesh.MarkAsNotHavingNavigationData();

	TArray<FStaticMaterial> Slots = Mesh.GetStaticMaterials();
	for (int32 Idx = 0; Idx < FMath::Min(Slots.Num(), Setup.Materials.Num()); ++Idx)
	{
		Slots[Idx].MaterialInterface = Setup.Materials[Idx];
	}
	Mesh.SetStaticMaterials(Slots);
}
} // namespace

void UMurimCityAssemblyLibrary::SetUpMeshes(const TArray<FMurimMeshSetup>& Setups, bool bSkipUnchangedBuild)
{
	TArray<UStaticMesh*> Meshes;
	Meshes.Reserve(Setups.Num());
	for (const FMurimMeshSetup& Setup : Setups)
	{
		if (Setup.Mesh)
		{
			Meshes.Add(Setup.Mesh);
		}
	}
	FStaticMeshCompilingManager::Get().FinishCompilation(Meshes);

	TArray<UStaticMesh*> MeshesToBuild;
	MeshesToBuild.Reserve(Meshes.Num());
	for (const FMurimMeshSetup& Setup : Setups)
	{
		UStaticMesh* const Mesh = Setup.Mesh;
		if (!Mesh)
		{
			continue;
		}
		Mesh->Modify();
		bool bRenderChanged = ApplyMeshRenderSettings(*Mesh, Setup);
		bRenderChanged |= ConfigureFoliageLods(*Mesh, Setup);
		ApplyMeshCollisionAndMaterials(*Mesh, Setup);
		if (!bSkipUnchangedBuild || bRenderChanged || !Mesh->GetRenderData())
		{
			MeshesToBuild.Add(Mesh);
		}
	}

	if (!MeshesToBuild.IsEmpty())
	{
		// Cache LOD0 MeshDescription before BatchBuild so StaticMeshBuild computes exact source-vertex ExtendedBounds
		// during in-place reconfigure (matching fresh FBX import instead of falling back to padded Nanite bounds).
		for (UStaticMesh* const Mesh : MeshesToBuild)
		{
			Mesh->GetMeshDescription(0);
		}
		UStaticMesh::BatchBuild(MeshesToBuild, true);
		FStaticMeshCompilingManager::Get().FinishCompilation(MeshesToBuild);
		for (UStaticMesh* const Mesh : MeshesToBuild)
		{
			Mesh->ClearMeshDescriptions();
			Mesh->MarkAsNotHavingNavigationData();
		}
	}
}

AActor* UMurimCityAssemblyLibrary::SpawnInstanceBatch(UWorld* World, const FString& Label, FName Folder,
                                                      UStaticMesh* Mesh, const TArray<FTransform>& Transforms,
                                                      const TArray<float>& CustomData,
                                                      const FMurimBatchOptions& Options)
{
	FMurimBatchEntry Entry;
	Entry.ComponentName = TEXT("Instances");
	Entry.Mesh = Mesh;
	Entry.Transforms = Transforms;
	Entry.CustomData = CustomData;
	Entry.Options = Options;
	return SpawnInstanceContainer(World, Label, Folder, {Entry});
}

AActor* UMurimCityAssemblyLibrary::SpawnInstanceContainer(UWorld* World, const FString& Label, FName Folder,
                                                          const TArray<FMurimBatchEntry>& Entries)
{
	if (!World || Entries.IsEmpty())
	{
		return nullptr;
	}
	FActorSpawnParameters SpawnParams;
	SpawnParams.OverrideLevel = World->GetCurrentLevel();
	AActor* const Owner = World->SpawnActor<AActor>(SpawnParams);
	if (!Owner)
	{
		return nullptr;
	}
	Owner->SetActorLabel(Label);
	Owner->SetFolderPath(Folder);

	USceneComponent* Root = nullptr;
	for (int32 Index = 0; Index < Entries.Num(); ++Index)
	{
		UInstancedStaticMeshComponent* const Comp = AddInstanceComponentToActor(Owner, Root, Entries[Index], Index);
		if (!Comp)
		{
			Owner->Destroy();
			return nullptr;
		}
		if (!Root)
		{
			Root = Comp;
		}
	}
	return Owner;
}

bool UMurimCityAssemblyLibrary::CreateStreamingSublevel(UWorld* World, const FString& PackagePath)
{
	if (!World || !FPackageName::IsValidLongPackageName(PackagePath))
	{
		return false;
	}
	const FString Filename =
	    FPackageName::LongPackageNameToFilename(PackagePath, FPackageName::GetMapPackageExtension());
	UEditorLevelUtils::FCreateNewStreamingLevelForWorldParams Params(ULevelStreamingDynamic::StaticClass(), Filename);
	Params.bUseExternalActors = false;
	Params.bUseSaveAs = false;
	Params.bCreateWorldPartition = false;
	ULevelStreaming* const Streaming = UEditorLevelUtils::CreateNewStreamingLevelForWorld(*World, Params);
	if (!Streaming || !Streaming->GetLoadedLevel())
	{
		return false;
	}
	if (ULevelStreamingDynamic* const Dynamic = Cast<ULevelStreamingDynamic>(Streaming))
	{
		Dynamic->bInitiallyLoaded = false;
		Dynamic->bInitiallyVisible = false;
	}
	Streaming->SetShouldBeVisibleInEditor(true);
	World->MarkPackageDirty();
	return true;
}

void UMurimCityAssemblyLibrary::SetCurrentLevelToPersistent(UWorld* World)
{
	if (World && World->PersistentLevel)
	{
		World->SetCurrentLevel(World->PersistentLevel);
	}
}

bool UMurimCityAssemblyLibrary::SaveStreamingSublevels(UWorld* World)
{
	if (!World)
	{
		return false;
	}
	bool bAllSaved = true;
	for (ULevelStreaming* const Streaming : World->GetStreamingLevels())
	{
		if (ULevel* const Loaded = Streaming ? Streaming->GetLoadedLevel() : nullptr)
		{
			bAllSaved &= FEditorFileUtils::SaveLevel(Loaded);
		}
	}
	return bAllSaved;
}

void UMurimCityAssemblyLibrary::EnsureStreamingSublevelsLoaded(UWorld* World)
{
	if (!World)
	{
		return;
	}
	for (ULevelStreaming* const Streaming : World->GetStreamingLevels())
	{
		if (Streaming)
		{
			Streaming->SetShouldBeVisibleInEditor(true);
			Streaming->SetShouldBeLoaded(true);
			Streaming->SetShouldBeVisible(true);
		}
	}
	World->FlushLevelStreaming(EFlushLevelStreamingType::Full);
}
