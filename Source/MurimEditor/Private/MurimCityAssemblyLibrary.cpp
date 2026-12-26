#include "MurimCityAssemblyLibrary.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/CollisionProfile.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "PhysicsEngine/BodySetup.h"
#include "StaticMeshCompiler.h"

namespace
{
constexpr int32 CustomFloatsPerInstance = 3;
constexpr int32 DarkWindowsDataIndex = 1;
constexpr int32 ShelteredDataIndex = 3;
constexpr float CullFadeStart = 0.85f;
} // namespace

void UMurimCityAssemblyLibrary::SetUpMeshes(const TArray<FMurimMeshSetup>& Setups)
{
	TArray<UStaticMesh*> Meshes;
	for (const FMurimMeshSetup& Setup : Setups)
	{
		if (Setup.Mesh)
		{
			Meshes.Add(Setup.Mesh);
		}
	}
	FStaticMeshCompilingManager::Get().FinishCompilation(Meshes);
	for (const FMurimMeshSetup& Setup : Setups)
	{
		UStaticMesh* const Mesh = Setup.Mesh;
		if (!Mesh)
		{
			continue;
		}
		Mesh->Modify();
		FMeshBuildSettings& Build = Mesh->GetSourceModel(0).BuildSettings;
		Build.bRecomputeNormals = false;
		Build.bRecomputeTangents = true;
		Build.bUseMikkTSpace = true;
		Build.bGenerateLightmapUVs = false;
		Build.bUseFullPrecisionUVs = true;
		Build.DistanceFieldResolutionScale = Setup.DistanceFieldScale;
		Build.bGenerateDistanceFieldAsIfTwoSided = Setup.bFoliage;

		FMeshNaniteSettings Nanite = Mesh->GetNaniteSettings();
		Nanite.bEnabled = Setup.bNanite;
		Nanite.ShapePreservation =
		    Setup.bFoliage ? ENaniteShapePreservation::PreserveArea : ENaniteShapePreservation::None;
		if (Setup.FallbackShare > 0.0f)
		{
			Nanite.FallbackTarget = ENaniteFallbackTarget::PercentTriangles;
			Nanite.FallbackPercentTriangles = FMath::Min(Setup.FallbackShare, 1.0f);
		}
		Mesh->SetNaniteSettings(Nanite);

		if (UBodySetup* const Body = Mesh->GetBodySetup(); Body && Setup.bComplexCollision)
		{
			Body->CollisionTraceFlag = CTF_UseComplexAsSimple;
			Body->InvalidatePhysicsData();
		}
		TArray<FStaticMaterial> Slots = Mesh->GetStaticMaterials();
		for (int32 Idx = 0; Idx < FMath::Min(Slots.Num(), Setup.Materials.Num()); ++Idx)
		{
			Slots[Idx].MaterialInterface = Setup.Materials[Idx];
		}
		Mesh->SetStaticMaterials(Slots);
	}
	UStaticMesh::BatchBuild(Meshes, true);
	FStaticMeshCompilingManager::Get().FinishCompilation(Meshes);
}

AActor* UMurimCityAssemblyLibrary::SpawnInstanceBatch(UWorld* World, const FString& Label, FName Folder,
                                                      UStaticMesh* Mesh, const TArray<FTransform>& Transforms,
                                                      const TArray<float>& CustomData,
                                                      const FMurimBatchOptions& Options)
{
	if (!World || !Mesh || Transforms.IsEmpty() ||
	    CustomData.Num() != Transforms.Num() * CustomFloatsPerInstance)
	{
		return nullptr;
	}
	FBox Extent(ForceInit);
	for (const FTransform& Transform : Transforms)
	{
		Extent += Transform.GetLocation();
	}
	AActor* const Owner = World->SpawnActor<AActor>();
	if (!Owner)
	{
		return nullptr;
	}
	Owner->SetActorLabel(Label);
	Owner->SetFolderPath(Folder);

	// The hierarchical tree only helps meshes that cannot use Nanite, since the scene culls the others per cluster.
	UClass* const Kind = Mesh->IsNaniteEnabled() ? UInstancedStaticMeshComponent::StaticClass()
	                                             : UHierarchicalInstancedStaticMeshComponent::StaticClass();
	UInstancedStaticMeshComponent* const Batch =
	    NewObject<UInstancedStaticMeshComponent>(Owner, Kind, TEXT("Instances"), RF_Transactional);
	Batch->SetMobility(EComponentMobility::Static);
	Batch->SetWorldLocation(Extent.GetCenter());
	Owner->SetRootComponent(Batch);
	Owner->AddInstanceComponent(Batch);
	Batch->SetStaticMesh(Mesh);
	Batch->SetCollisionProfileName(Options.CollisionProfile);
	Batch->SetCastShadow(Options.bCastShadow);
	Batch->bAffectDistanceFieldLighting = Options.bAffectIndirect;
	Batch->bAffectDynamicIndirectLighting = Options.bAffectIndirect;
	Batch->WorldPositionOffsetDisableDistance = Options.WindDistanceCm;
	if (Options.CullDistanceCm > 0)
	{
		Batch->SetCullDistances(FMath::RoundToInt(Options.CullDistanceCm * CullFadeStart), Options.CullDistanceCm);
	}
	Batch->SetDefaultCustomPrimitiveDataFloat(DarkWindowsDataIndex, Options.bDarkWindows ? 1.0f : 0.0f);
	Batch->SetDefaultCustomPrimitiveDataFloat(ShelteredDataIndex, Options.bDry ? 1.0f : 0.0f);
	Batch->SetNumCustomDataFloats(CustomFloatsPerInstance);
	Batch->RegisterComponent();
	Batch->AddInstances(Transforms, false, true);
	for (int32 Idx = 0; Idx < Transforms.Num(); ++Idx)
	{
		Batch->SetCustomData(Idx, MakeArrayView(&CustomData[Idx * CustomFloatsPerInstance], CustomFloatsPerInstance),
		                     Idx + 1 == Transforms.Num());
	}
	return Owner;
}
