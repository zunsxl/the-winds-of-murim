#include "MurimVfxBuilderLibrary.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "Core/MurimConstants.h"
#include "FileHelpers.h"
#include "Misc/PackageName.h"
#include "NiagaraEditorSettings.h"
#include "NiagaraEmitter.h"
#include "NiagaraEmitterHandle.h"
#include "NiagaraExternalSystemEditorUtilities.h"
#include "NiagaraScript.h"
#include "NiagaraSpriteRendererProperties.h"
#include "NiagaraSystem.h"
#include "NiagaraSystemFactoryNew.h"
#include "NiagaraTypes.h"
#include "UObject/Package.h"

DEFINE_LOG_CATEGORY_STATIC(LogMurimVfxBuilder, Log, All);

namespace
{
	enum class EMurimWeatherVfxKind : uint8
	{
		Invalid = 0,
		Mist,
		RainWithRipples,
		Snow,
		AutumnLeaves2x2SubUV
	};

	struct FEmitterRecipe
	{
		FName EmitterName;
		float SpawnRate = 100.0f;
		float LifetimeMin = 1.0f;
		float LifetimeMax = 1.5f;
		FVector2f SpriteSize = FVector2f(20.0f, 20.0f);
		FVector3f BoxSize = FVector3f(3600.0f, 3600.0f, 300.0f);
		FVector3f BoxOffset = FVector3f::ZeroVector;
		FVector3f BaseVelocity = FVector3f(0.0f, 0.0f, -200.0f);
		float WindScale = 200.0f;
		float CurlStrength = 0.0f;
		float CurlFrequency = 0.5f;
		FLinearColor BaseColor = FLinearColor::White;
		ENiagaraSpriteAlignment Alignment = ENiagaraSpriteAlignment::Unaligned;
		ENiagaraSpriteFacingMode FacingMode = ENiagaraSpriteFacingMode::FaceCamera;
		FVector2D SubImageSize = FVector2D(1.0, 1.0);
		bool bHorizontalFlat = false;
		bool bEnableSubUV = false;
		bool bExpandSize = false;
		int32 MaxParticles = 1000;
	};

	EMurimWeatherVfxKind ParseVfxKind(const FString& SystemKind)
	{
		if (SystemKind.Equals(TEXT("Mist"), ESearchCase::IgnoreCase))
		{
			return EMurimWeatherVfxKind::Mist;
		}
		if (SystemKind.Equals(TEXT("RainWithRipples"), ESearchCase::IgnoreCase))
		{
			return EMurimWeatherVfxKind::RainWithRipples;
		}
		if (SystemKind.Equals(TEXT("Snow"), ESearchCase::IgnoreCase))
		{
			return EMurimWeatherVfxKind::Snow;
		}
		if (SystemKind.Equals(TEXT("AutumnLeaves2x2SubUV"), ESearchCase::IgnoreCase))
		{
			return EMurimWeatherVfxKind::AutumnLeaves2x2SubUV;
		}
		return EMurimWeatherVfxKind::Invalid;
	}

	UNiagaraSystem* CreateFreshSystemPackage(const FString& PackagePath, FString& OutPkgName)
	{
		OutPkgName = FPackageName::ObjectPathToPackageName(PackagePath);
		if (!FPackageName::IsValidLongPackageName(OutPkgName))
		{
			return nullptr;
		}
		const FString AssetName = FPackageName::GetLongPackageAssetName(OutPkgName);
		UPackage* Package = CreatePackage(*OutPkgName);
		if (!Package)
		{
			return nullptr;
		}
		if (UObject* Existing = StaticFindObjectFast(UObject::StaticClass(), Package, FName(*AssetName)))
		{
			Existing->Rename(nullptr, GetTransientPackage(), REN_DontCreateRedirectors | REN_NonTransactional);
			Existing->ClearFlags(RF_Public | RF_Standalone);
		}
		UNiagaraSystem* System = NewObject<UNiagaraSystem>(Package, FName(*AssetName), RF_Public | RF_Standalone | RF_Transactional);
		if (System)
		{
			UNiagaraSystemFactoryNew::InitializeSystem(System, true);
			Package->SetAssetAccessSpecifier(EAssetAccessSpecifier::Public);
			FAssetRegistryModule::AssetCreated(System);
		}
		return System;
	}

	void RegisterMurimUserParameters(UNiagaraSystem* System, FNiagaraExternalEditContext& Context)
	{
		FNiagaraExt_UserVariable SpawnScaleVar;
		SpawnScaleVar.Name = MurimNiagaraParams::SpawnRateScale;
		SpawnScaleVar.Type = FNiagaraTypeDefinition::GetFloatDef();
		SpawnScaleVar.DefaultValue.InitializeAs<FNiagaraFloat>(FNiagaraFloat(1.0f));
		UNiagaraExternalEditUtilities::AddUserVariable(System, SpawnScaleVar, Context);

		FNiagaraExt_UserVariable SimSpeedVar;
		SimSpeedVar.Name = MurimNiagaraParams::SimulationSpeed;
		SimSpeedVar.Type = FNiagaraTypeDefinition::GetFloatDef();
		SimSpeedVar.DefaultValue.InitializeAs<FNiagaraFloat>(FNiagaraFloat(1.0f));
		UNiagaraExternalEditUtilities::AddUserVariable(System, SimSpeedVar, Context);

		FNiagaraExt_UserVariable WindVar;
		WindVar.Name = MurimNiagaraParams::WindVector;
		WindVar.Type = FNiagaraTypeDefinition::GetVec3Def();
		const FVector3f DefaultWind(0.25f, 0.14f, 0.0f);
		WindVar.DefaultValue.InitializeAs(FNiagaraTypeDefinition::GetVec3Struct(), reinterpret_cast<const uint8*>(&DefaultWind));
		UNiagaraExternalEditUtilities::AddUserVariable(System, WindVar, Context);
	}

	UNiagaraEmitter* LoadMinimalTemplateEmitter()
	{
		const FSoftObjectPath DefaultPath = GetDefault<UNiagaraEditorSettings>()->DefaultEmptyEmitter;
		if (DefaultPath.IsValid())
		{
			if (UNiagaraEmitter* Emitter = Cast<UNiagaraEmitter>(DefaultPath.TryLoad()))
			{
				return Emitter;
			}
		}
		return LoadObject<UNiagaraEmitter>(nullptr, TEXT("/Niagara/DefaultAssets/Templates/Emitters/Minimal.Minimal"));
	}

	struct FModuleLookupSpec
	{
		FName EmitterName;
		FName ScriptName;
		const TCHAR* ScriptAssetPath = nullptr;
		const TCHAR* Prefix = nullptr;
	};

	FName EnsureModuleInStack(
		UNiagaraSystem* System,
		const FModuleLookupSpec& Spec,
		FNiagaraExternalEditContext& Context,
		FNiagaraExt_ModuleTopology& OutTopology)
	{
		FNiagaraExt_StackItemReference ScriptRef(System, Spec.EmitterName, Spec.ScriptName);
		FNiagaraExt_ScriptStackTopology StackTopo;
		UNiagaraExternalEditUtilities::GetScriptStackTopology(ScriptRef, StackTopo, Context);

		for (const FNiagaraExt_ModuleTopology& Mod : StackTopo.Modules)
		{
			if (Mod.ModuleName.ToString().StartsWith(Spec.Prefix, ESearchCase::IgnoreCase))
			{
				FNiagaraExt_StackItemReference ModRef(System, Spec.EmitterName, Spec.ScriptName, Mod.ModuleName);
				UNiagaraExternalEditUtilities::GetModuleTopology(ModRef, OutTopology, Context);
				return Mod.ModuleName;
			}
		}

		UNiagaraScript* ModuleAsset = LoadObject<UNiagaraScript>(nullptr, Spec.ScriptAssetPath);
		if (!ModuleAsset)
		{
			return NAME_None;
		}
		UNiagaraExternalEditUtilities::AddModule(ScriptRef, ModuleAsset, OutTopology, Context);
		return OutTopology.ModuleName;
	}

	bool FindEditableInputName(
		const FNiagaraExt_ModuleTopology& ModTopo,
		std::initializer_list<const TCHAR*> Candidates,
		FName& OutInputName)
	{
		for (const TCHAR* Candidate : Candidates)
		{
			for (const FNiagaraExt_StackInputTopology& In : ModTopo.Inputs)
			{
				if (In.bIsVisible && In.bIsEditable && In.Name.ToString().Equals(Candidate, ESearchCase::IgnoreCase))
				{
					OutInputName = In.Name;
					return true;
				}
			}
		}
		return false;
	}

	template <typename TVal>
	void SetTypedInput(
		const FNiagaraExt_StackItemReference& ModRef,
		const FNiagaraExt_ModuleTopology& ModTopo,
		std::initializer_list<const TCHAR*> Candidates,
		const TVal& Value,
		FNiagaraExternalEditContext& Context)
	{
		FName InputName;
		if (!FindEditableInputName(ModTopo, Candidates, InputName))
		{
			return;
		}
		FNiagaraExt_StackItemReference InputRef = ModRef;
		InputRef.InputNameStack.Add(InputName);
		FNiagaraExt_StackInputValue Val;
		if constexpr (std::is_same_v<TVal, FVector2f>)
		{
			Val.InitializeAs(FNiagaraTypeDefinition::GetVec2Struct(), reinterpret_cast<const uint8*>(&Value));
		}
		else if constexpr (std::is_same_v<TVal, FVector3f>)
		{
			Val.InitializeAs(FNiagaraTypeDefinition::GetVec3Struct(), reinterpret_cast<const uint8*>(&Value));
		}
		else
		{
			Val.InitializeAs<TVal>(Value);
		}
		UNiagaraExternalEditUtilities::SetStackInputData(InputRef, Val, Context);
	}

	void SetInputEnumByName(
		const FNiagaraExt_StackItemReference& ModRef,
		FName InputName,
		const FString& DesiredSubstring,
		FNiagaraExternalEditContext& Context)
	{
		FNiagaraExt_StackItemReference InputRef = ModRef;
		InputRef.InputNameStack.Add(InputName);
		FNiagaraExt_StackInputValue CurVal;
		UNiagaraExternalEditUtilities::GetStackInputData(InputRef, CurVal, Context);
		const FNiagaraExt_StackInputData_Enum* EnumData = CurVal.GetPtr<FNiagaraExt_StackInputData_Enum>();
		if (!EnumData || !EnumData->Enum)
		{
			return;
		}
		for (int32 Idx = 0; Idx < EnumData->Enum->NumEnums() - 1; ++Idx)
		{
			if (EnumData->Enum->GetNameStringByIndex(Idx).Contains(DesiredSubstring, ESearchCase::IgnoreCase))
			{
				FNiagaraExt_StackInputValue NewVal;
				FNiagaraExt_StackInputData_Enum& NewEnum = NewVal.InitializeAs<FNiagaraExt_StackInputData_Enum>();
				NewEnum.Enum = EnumData->Enum;
				NewEnum.EnumName = FName(*EnumData->Enum->GetNameByIndex(Idx).ToString());
				UNiagaraExternalEditUtilities::SetStackInputData(InputRef, NewVal, Context);
				return;
			}
		}
	}

	void BindFloatMultiplyUserParam(
		const FNiagaraExt_StackItemReference& ModRef,
		FName InputName,
		float BaseScalar,
		FName UserParamName,
		FNiagaraExternalEditContext& Context)
	{
		UNiagaraScript* MulFloat = LoadObject<UNiagaraScript>(nullptr, TEXT("/Niagara/DynamicInputs/Multiply/Multiply_Float.Multiply_Float"));
		if (!MulFloat)
		{
			return;
		}
		FNiagaraExt_StackItemReference InputRef = ModRef;
		InputRef.InputNameStack.Add(InputName);

		FNiagaraExt_StackInputValue DynVal;
		DynVal.InitializeAs<FNiagaraExt_StackInputData_DynamicInput>().DynamicInputAsset = MulFloat;
		UNiagaraExternalEditUtilities::SetStackInputData(InputRef, DynVal, Context);

		FNiagaraExt_DynamicInputChainRef Chain;
		UNiagaraExternalEditUtilities::GetDynamicInputChain(InputRef, Chain, Context);
		const TArray<FNiagaraExt_DynamicInputChainRef>& SubInputs = Chain.Get().Inputs;
		if (SubInputs.Num() >= 2)
		{
			FNiagaraExt_StackItemReference RefA = InputRef;
			RefA.InputNameStack.Add(SubInputs[0].Get().Name);
			FNiagaraExt_StackInputValue ValA;
			ValA.InitializeAs<FNiagaraFloat>(FNiagaraFloat(BaseScalar));
			UNiagaraExternalEditUtilities::SetStackInputData(RefA, ValA, Context);

			FNiagaraExt_StackItemReference RefB = InputRef;
			RefB.InputNameStack.Add(SubInputs[1].Get().Name);
			FNiagaraExt_StackInputValue ValB;
			FNiagaraExt_StackInputData_Linked& Linked = ValB.InitializeAs<FNiagaraExt_StackInputData_Linked>();
			Linked.LinkedVariable.Name = UserParamName;
			Linked.LinkedVariable.Type = FNiagaraTypeDefinition::GetFloatDef();
			UNiagaraExternalEditUtilities::SetStackInputData(RefB, ValB, Context);
		}
	}

	void BindVec3MultiplyUserParam(
		const FNiagaraExt_StackItemReference& ModRef,
		FName InputName,
		float WindScale,
		FName UserParamName,
		FNiagaraExternalEditContext& Context)
	{
		UNiagaraScript* MulVec = LoadObject<UNiagaraScript>(nullptr, TEXT("/Niagara/DynamicInputs/Multiply/Multiply_VectorByFloat.Multiply_VectorByFloat"));
		if (!MulVec)
		{
			return;
		}
		FNiagaraExt_StackItemReference InputRef = ModRef;
		InputRef.InputNameStack.Add(InputName);

		FNiagaraExt_StackInputValue DynVal;
		DynVal.InitializeAs<FNiagaraExt_StackInputData_DynamicInput>().DynamicInputAsset = MulVec;
		UNiagaraExternalEditUtilities::SetStackInputData(InputRef, DynVal, Context);

		FNiagaraExt_DynamicInputChainRef Chain;
		UNiagaraExternalEditUtilities::GetDynamicInputChain(InputRef, Chain, Context);
		for (const FNiagaraExt_DynamicInputChainRef& ChildEntry : Chain.Get().Inputs)
		{
			const FNiagaraExt_DynamicInputChain& Child = ChildEntry.Get();
			FNiagaraExt_StackItemReference ChildRef = InputRef;
			ChildRef.InputNameStack.Add(Child.Name);
			if (Child.Type == FNiagaraTypeDefinition::GetVec3Def())
			{
				FNiagaraExt_StackInputValue LinkVal;
				FNiagaraExt_StackInputData_Linked& Linked = LinkVal.InitializeAs<FNiagaraExt_StackInputData_Linked>();
				Linked.LinkedVariable.Name = UserParamName;
				Linked.LinkedVariable.Type = FNiagaraTypeDefinition::GetVec3Def();
				UNiagaraExternalEditUtilities::SetStackInputData(ChildRef, LinkVal, Context);
			}
			else if (Child.Type == FNiagaraTypeDefinition::GetFloatDef())
			{
				FNiagaraExt_StackInputValue ScalarVal;
				ScalarVal.InitializeAs<FNiagaraFloat>(FNiagaraFloat(WindScale));
				UNiagaraExternalEditUtilities::SetStackInputData(ChildRef, ScalarVal, Context);
			}
		}
	}

	void ConfigureEmitterPropertiesAndRenderer(
		UNiagaraSystem* System,
		const FEmitterRecipe& Recipe,
		UMaterialInterface* Material)
	{
		for (FNiagaraEmitterHandle& Handle : System->GetEmitterHandles())
		{
			if (Handle.GetName() != Recipe.EmitterName)
			{
				continue;
			}
			FVersionedNiagaraEmitterData* Data = Handle.GetEmitterData();
			if (!Data)
			{
				return;
			}
			Data->SimTarget = ENiagaraSimTarget::CPUSim;
			Data->bLocalSpace = false;
			Data->bDeterminism = true;
			Data->RandomSeed = 20260101;
			Data->CalculateBoundsMode = ENiagaraEmitterCalculateBoundMode::Fixed;
			Data->FixedBounds = FBox(FVector(-6000.0, -6000.0, -4000.0), FVector(6000.0, 6000.0, 4000.0));
			Data->AllocationMode = EParticleAllocationMode::FixedCount;
			Data->PreAllocationCount = FMath::Max(1, Recipe.MaxParticles);

			for (UNiagaraRendererProperties* Renderer : Data->GetRenderers())
			{
				if (UNiagaraSpriteRendererProperties* Sprite = Cast<UNiagaraSpriteRendererProperties>(Renderer))
				{
					if (Material)
					{
						Sprite->Material = Material;
					}
					Sprite->Alignment = Recipe.Alignment;
					Sprite->FacingMode = Recipe.FacingMode;
					Sprite->SubImageSize = Recipe.SubImageSize;
					Sprite->bSubImageBlend = false;
					Sprite->bCastShadows = false;
				}
			}
			return;
		}
	}

	void ConfigureSpawnModules(UNiagaraSystem* System, const FEmitterRecipe& Recipe, FNiagaraExternalEditContext& Context)
	{
		FNiagaraExt_ModuleTopology SpawnRateTopo;
		const FName SpawnRateMod = EnsureModuleInStack(
			System,
			{Recipe.EmitterName, TEXT("EmitterUpdateScript"), TEXT("/Niagara/Modules/Emitter/SpawnRate.SpawnRate"), TEXT("SpawnRate")},
			Context, SpawnRateTopo);
		if (!SpawnRateMod.IsNone())
		{
			FNiagaraExt_StackItemReference ModRef(System, Recipe.EmitterName, TEXT("EmitterUpdateScript"), SpawnRateMod);
			FName SpawnInput;
			if (FindEditableInputName(SpawnRateTopo, {TEXT("SpawnRate")}, SpawnInput))
			{
				BindFloatMultiplyUserParam(ModRef, SpawnInput, Recipe.SpawnRate, MurimNiagaraParams::SpawnRateScale, Context);
			}
		}

		FNiagaraExt_ModuleTopology InitTopo;
		const FName InitMod = EnsureModuleInStack(
			System,
			{Recipe.EmitterName, TEXT("ParticleSpawnScript"), TEXT("/Niagara/Modules/Spawn/Initialization/InitializeParticle.InitializeParticle"), TEXT("InitializeParticle")},
			Context, InitTopo);
		if (!InitMod.IsNone())
		{
			FNiagaraExt_StackItemReference InitRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"), InitMod);
			SetTypedInput<FNiagaraFloat>(InitRef, InitTopo, {TEXT("Lifetime"), TEXT("Lifetime Min")}, FNiagaraFloat(Recipe.LifetimeMin), Context);
			SetTypedInput<FNiagaraFloat>(InitRef, InitTopo, {TEXT("Lifetime Max")}, FNiagaraFloat(Recipe.LifetimeMax), Context);
			SetTypedInput<FLinearColor>(InitRef, InitTopo, {TEXT("Color")}, Recipe.BaseColor, Context);
			SetInputEnumByName(InitRef, TEXT("Sprite Size Mode"), TEXT("NonUniform"), Context);
			UNiagaraExternalEditUtilities::GetModuleTopology(InitRef, InitTopo, Context);
			SetTypedInput<FVector2f>(InitRef, InitTopo, {TEXT("Sprite Size"), TEXT("Uniform Sprite Size")}, Recipe.SpriteSize, Context);
		}

		FNiagaraExt_ModuleTopology BoxTopo;
		const FName BoxMod = EnsureModuleInStack(
			System,
			{Recipe.EmitterName, TEXT("ParticleSpawnScript"), TEXT("/Niagara/Modules/Spawn/Location/BoxLocation.BoxLocation"), TEXT("BoxLocation")},
			Context, BoxTopo);
		if (!BoxMod.IsNone())
		{
			FNiagaraExt_StackItemReference BoxRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"), BoxMod);
			SetTypedInput<FVector3f>(BoxRef, BoxTopo, {TEXT("Box Size")}, Recipe.BoxSize, Context);
			SetTypedInput<FVector3f>(BoxRef, BoxTopo, {TEXT("Box Offset"), TEXT("Offset")}, Recipe.BoxOffset, Context);
		}

		FNiagaraExt_ModuleTopology VelTopo;
		const FName VelMod = EnsureModuleInStack(
			System,
			{Recipe.EmitterName, TEXT("ParticleSpawnScript"), TEXT("/Niagara/Modules/Spawn/Velocity/AddVelocity.AddVelocity"), TEXT("AddVelocity")},
			Context, VelTopo);
		if (!VelMod.IsNone())
		{
			FNiagaraExt_StackItemReference VelRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"), VelMod);
			SetTypedInput<FVector3f>(VelRef, VelTopo, {TEXT("Velocity")}, Recipe.BaseVelocity, Context);
		}
	}

	void ConfigureUpdateForces(UNiagaraSystem* System, const FEmitterRecipe& Recipe, FNiagaraExternalEditContext& Context)
	{
		if (Recipe.WindScale > 0.0f)
		{
			FNiagaraExt_ModuleTopology WindTopo;
			const FName WindMod = EnsureModuleInStack(
				System,
				{Recipe.EmitterName, TEXT("ParticleUpdateScript"), TEXT("/Niagara/Modules/Update/Forces/WindForce.WindForce"), TEXT("WindForce")},
				Context, WindTopo);
			FName WindInput;
			if (!WindMod.IsNone() && FindEditableInputName(WindTopo, {TEXT("Wind Velocity"), TEXT("Wind Speed"), TEXT("Wind")}, WindInput))
			{
				FNiagaraExt_StackItemReference WindRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), WindMod);
				BindVec3MultiplyUserParam(WindRef, WindInput, Recipe.WindScale, MurimNiagaraParams::WindVector, Context);
			}
		}

		if (Recipe.CurlStrength > 0.0f)
		{
			FNiagaraExt_ModuleTopology CurlTopo;
			const FName CurlMod = EnsureModuleInStack(
				System,
				{Recipe.EmitterName, TEXT("ParticleUpdateScript"), TEXT("/Niagara/Modules/Update/Forces/CurlNoiseForce.CurlNoiseForce"), TEXT("CurlNoiseForce")},
				Context, CurlTopo);
			if (!CurlMod.IsNone())
			{
				FNiagaraExt_StackItemReference CurlRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), CurlMod);
				SetTypedInput<FNiagaraFloat>(CurlRef, CurlTopo, {TEXT("Noise Strength")}, FNiagaraFloat(Recipe.CurlStrength), Context);
				SetTypedInput<FNiagaraFloat>(CurlRef, CurlTopo, {TEXT("Noise Frequency")}, FNiagaraFloat(Recipe.CurlFrequency), Context);
			}
		}
	}

	void ConfigureUpdateAppearance(UNiagaraSystem* System, const FEmitterRecipe& Recipe, FNiagaraExternalEditContext& Context)
	{
		if (Recipe.bExpandSize)
		{
			FNiagaraExt_ModuleTopology ScaleTopo;
			const FName ScaleMod = EnsureModuleInStack(
				System,
				{Recipe.EmitterName, TEXT("ParticleUpdateScript"), TEXT("/Niagara/Modules/Update/Size/ScaleSpriteSize.ScaleSpriteSize"), TEXT("ScaleSpriteSize")},
				Context, ScaleTopo);
			if (!ScaleMod.IsNone())
			{
				FNiagaraExt_StackItemReference ScaleRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), ScaleMod);
				SetTypedInput<FVector2f>(ScaleRef, ScaleTopo, {TEXT("Scale Factor")}, FVector2f(2.2f, 2.2f), Context);
			}
		}

		if (Recipe.bEnableSubUV)
		{
			FNiagaraExt_ModuleTopology SubUvTopo;
			const FName SubUvMod = EnsureModuleInStack(
				System,
				{Recipe.EmitterName, TEXT("ParticleUpdateScript"), TEXT("/Niagara/Modules/Update/SubUV/SubUVAnimation.SubUVAnimation"), TEXT("SubUVAnimation")},
				Context, SubUvTopo);
			if (!SubUvMod.IsNone())
			{
				FNiagaraExt_StackItemReference SubUvRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), SubUvMod);
				SetTypedInput<FNiagaraFloat>(SubUvRef, SubUvTopo, {TEXT("Start Frame"), TEXT("Sub Image Index")}, FNiagaraFloat(0.0f), Context);
			}
		}

		if (Recipe.bHorizontalFlat)
		{
			FNiagaraExt_ModuleTopology FaceTopo;
			const FName FaceMod = EnsureModuleInStack(
				System,
				{Recipe.EmitterName, TEXT("ParticleUpdateScript"), TEXT("/Niagara/Modules/Update/Renderers/Sprite/SpriteFacingAndAlignment.SpriteFacingAndAlignment"), TEXT("SpriteFacingAndAlignment")},
				Context, FaceTopo);
			if (!FaceMod.IsNone())
			{
				FNiagaraExt_StackItemReference FaceRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), FaceMod);
				SetTypedInput<FVector3f>(FaceRef, FaceTopo, {TEXT("Sprite Facing")}, FVector3f(0.0f, 0.0f, 1.0f), Context);
				SetTypedInput<FVector3f>(FaceRef, FaceTopo, {TEXT("Sprite Alignment")}, FVector3f(1.0f, 0.0f, 0.0f), Context);
			}
		}
	}

	void ConfigureUpdateModules(UNiagaraSystem* System, const FEmitterRecipe& Recipe, FNiagaraExternalEditContext& Context)
	{
		ConfigureUpdateForces(System, Recipe, Context);
		ConfigureUpdateAppearance(System, Recipe, Context);
	}

	void BuildEmitterFromRecipe(
		UNiagaraSystem* System,
		UNiagaraEmitter* TemplateEmitter,
		const FEmitterRecipe& Recipe,
		UMaterialInterface* Material,
		FNiagaraExternalEditContext& Context)
	{
		FNiagaraExt_EmitterTopology EmitterTopo;
		UNiagaraExternalEditUtilities::AddEmitter(TemplateEmitter, Recipe.EmitterName, EmitterTopo, Context);
		ConfigureSpawnModules(System, Recipe, Context);
		ConfigureUpdateModules(System, Recipe, Context);
		ConfigureEmitterPropertiesAndRenderer(System, Recipe, Material);
	}

	FEmitterRecipe MakeMistRecipe(int32 MaxParticles)
	{
		FEmitterRecipe R;
		R.EmitterName = TEXT("ValleyMist");
		R.MaxParticles = MaxParticles;
		R.LifetimeMin = 12.0f;
		R.LifetimeMax = 16.0f;
		R.SpawnRate = FMath::Min(38.0f, static_cast<float>(MaxParticles) / 14.0f);
		R.SpriteSize = FVector2f(900.0f, 420.0f);
		R.BoxSize = FVector3f(5600.0f, 5600.0f, 350.0f);
		R.BaseVelocity = FVector3f(18.0f, 10.0f, 4.0f);
		R.WindScale = 120.0f;
		R.CurlStrength = 28.0f;
		R.CurlFrequency = 0.08f;
		R.BaseColor = FLinearColor(0.84f, 0.89f, 0.94f, 0.10f);
		return R;
	}

	FEmitterRecipe MakeRainRecipe(int32 MaxParticles, bool bSecondaryRipples)
	{
		FEmitterRecipe R;
		R.MaxParticles = MaxParticles;
		if (!bSecondaryRipples)
		{
			R.EmitterName = TEXT("RainStreaks");
			R.LifetimeMin = 1.0f;
			R.LifetimeMax = 1.25f;
			R.SpawnRate = FMath::Min(2800.0f, static_cast<float>(MaxParticles) / 1.15f);
			R.SpriteSize = FVector2f(9.0f, 185.0f);
			R.BoxSize = FVector3f(3800.0f, 3800.0f, 200.0f);
			R.BaseVelocity = FVector3f(0.0f, 0.0f, -1900.0f);
			R.WindScale = 450.0f;
			R.BaseColor = FLinearColor(0.82f, 0.88f, 0.95f, 0.36f);
			R.Alignment = ENiagaraSpriteAlignment::VelocityAligned;
			return R;
		}
		R.EmitterName = TEXT("SplashRipples");
		R.LifetimeMin = 0.38f;
		R.LifetimeMax = 0.52f;
		R.SpawnRate = FMath::Min(1800.0f, static_cast<float>(MaxParticles) / 0.5f);
		R.SpriteSize = FVector2f(24.0f, 24.0f);
		R.BoxSize = FVector3f(3400.0f, 3400.0f, 40.0f);
		R.BoxOffset = FVector3f(0.0f, 0.0f, -2200.0f);
		R.BaseVelocity = FVector3f::ZeroVector;
		R.BaseColor = FLinearColor(0.86f, 0.92f, 0.98f, 0.50f);
		R.Alignment = ENiagaraSpriteAlignment::CustomAlignment;
		R.FacingMode = ENiagaraSpriteFacingMode::CustomFacingVector;
		R.bHorizontalFlat = true;
		R.bExpandSize = true;
		return R;
	}

	FEmitterRecipe MakeSnowRecipe(int32 MaxParticles)
	{
		FEmitterRecipe R;
		R.EmitterName = TEXT("Snowflakes");
		R.MaxParticles = MaxParticles;
		R.LifetimeMin = 7.0f;
		R.LifetimeMax = 9.0f;
		R.SpawnRate = FMath::Min(460.0f, static_cast<float>(MaxParticles) / 8.0f);
		R.SpriteSize = FVector2f(20.0f, 20.0f);
		R.BoxSize = FVector3f(3800.0f, 3800.0f, 200.0f);
		R.BaseVelocity = FVector3f(0.0f, 0.0f, -185.0f);
		R.WindScale = 220.0f;
		R.CurlStrength = 65.0f;
		R.CurlFrequency = 0.35f;
		R.BaseColor = FLinearColor(0.94f, 0.97f, 1.00f, 0.65f);
		return R;
	}

	FEmitterRecipe MakeLeavesRecipe(int32 MaxParticles)
	{
		FEmitterRecipe R;
		R.EmitterName = TEXT("AutumnLeaves");
		R.MaxParticles = MaxParticles;
		R.LifetimeMin = 6.0f;
		R.LifetimeMax = 8.0f;
		R.SpawnRate = FMath::Min(150.0f, static_cast<float>(MaxParticles) / 7.0f);
		R.SpriteSize = FVector2f(32.0f, 32.0f);
		R.BoxSize = FVector3f(3600.0f, 3600.0f, 300.0f);
		R.BaseVelocity = FVector3f(0.0f, 0.0f, -125.0f);
		R.WindScale = 280.0f;
		R.CurlStrength = 95.0f;
		R.CurlFrequency = 0.45f;
		R.BaseColor = FLinearColor(1.0f, 0.72f, 0.38f, 0.95f);
		R.SubImageSize = FVector2D(2.0, 2.0);
		R.bEnableSubUV = true;
		return R;
	}

	FEmitterRecipe MakeWeatherRecipe(EMurimWeatherVfxKind Kind, int32 MaxParticles, bool bSecondaryRipples)
	{
		switch (Kind)
		{
			case EMurimWeatherVfxKind::Mist:
				return MakeMistRecipe(MaxParticles);
			case EMurimWeatherVfxKind::RainWithRipples:
				return MakeRainRecipe(MaxParticles, bSecondaryRipples);
			case EMurimWeatherVfxKind::Snow:
				return MakeSnowRecipe(MaxParticles);
			default:
				return MakeLeavesRecipe(MaxParticles);
		}
	}
}

UNiagaraSystem* UMurimVfxBuilderLibrary::BuildWeatherNiagaraSystem(
	const FString& PackagePath,
	const FString& SystemKind,
	UMaterialInterface* PrimaryMaterial,
	UMaterialInterface* SecondaryMaterial,
	int32 MaxParticles)
{
	const EMurimWeatherVfxKind Kind = ParseVfxKind(SystemKind);
	if (Kind == EMurimWeatherVfxKind::Invalid)
	{
		UE_LOG(LogMurimVfxBuilder, Error, TEXT("Unsupported SystemKind '%s'."), *SystemKind);
		return nullptr;
	}

	FString PkgName;
	UNiagaraSystem* System = CreateFreshSystemPackage(PackagePath, PkgName);
	UNiagaraEmitter* MinimalTemplate = LoadMinimalTemplateEmitter();
	if (!System || !MinimalTemplate)
	{
		return nullptr;
	}

	const int32 ClampedMax = FMath::Clamp(MaxParticles, 16, 12000);
	FNiagaraExternalEditContext Context(System);
	RegisterMurimUserParameters(System, Context);

	if (Kind == EMurimWeatherVfxKind::RainWithRipples)
	{
		const int32 StreakCap = FMath::Max(8, (ClampedMax * 3) / 4);
		const int32 RippleCap = FMath::Max(8, ClampedMax - StreakCap);
		BuildEmitterFromRecipe(System, MinimalTemplate, MakeWeatherRecipe(Kind, StreakCap, false), PrimaryMaterial, Context);
		BuildEmitterFromRecipe(System, MinimalTemplate, MakeWeatherRecipe(Kind, RippleCap, true), SecondaryMaterial ? SecondaryMaterial : PrimaryMaterial, Context);
	}
	else
	{
		BuildEmitterFromRecipe(System, MinimalTemplate, MakeWeatherRecipe(Kind, ClampedMax, false), PrimaryMaterial, Context);
	}

	System->RequestCompile(true);
	System->WaitForCompilationComplete(false, false);
	System->MarkPackageDirty();
	if (PkgName.StartsWith(TEXT("/Game/")))
	{
		UEditorLoadingAndSavingUtils::SavePackages({System->GetOutermost()}, /*bOnlyDirty=*/false);
	}
	return System;
}
